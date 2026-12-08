"""Official PDF fallback: deterministic offline acceptance checks."""
import io
import subprocess
import unittest
import urllib.error
from unittest.mock import patch
import write_dissection as wd

AID = '2611.13769'
STAMPED = ('arXiv:' + AID + 'v1 [cs.RO] 10 Nov 2026\n' + 'Readable research body with methods and results. ' * 130).encode()

def missing(code=404):
    return urllib.error.HTTPError('https://arxiv.org/html/' + AID, code, 'source unavailable', {}, None)

def extracted(text=STAMPED):
    return subprocess.CompletedProcess([], 0, stdout=text, stderr=b'')

class PdfFallback(unittest.TestCase):
    def test_existing_html_does_not_fetch_pdf(self):
        with patch.object(wd.urllib.request, 'urlopen', return_value=io.BytesIO(b'<title>Research</title><p>Body</p>')), patch.object(wd, '_pdf_fulltext') as pdf:
            self.assertEqual(wd.fetch_fulltext(AID), ('Research', 'Research Body'))
            pdf.assert_not_called()

    def test_missing_html_uses_official_pdf_and_preserves_cap(self):
        with patch.object(wd.urllib.request, 'urlopen', side_effect=[missing(), io.BytesIO(b'%PDF-source')]) as request, patch.object(wd.subprocess, 'run', return_value=extracted()) as parser:
            title, body = wd.fetch_fulltext(AID, cap=300)
            self.assertEqual(title, AID)
            self.assertEqual(len(body), 300)
            self.assertEqual(request.call_args_list[1].args[0].full_url, 'https://arxiv.org/pdf/' + AID)
            self.assertEqual(parser.call_args.kwargs['timeout'], 30)
            self.assertTrue(parser.call_args.kwargs['check'])

    def test_rate_limit_and_forbidden_are_not_bypassed(self):
        for code in (403, 429, 500):
            with self.subTest(code=code), patch.object(wd.urllib.request, 'urlopen', side_effect=missing(code)), patch.object(wd, '_pdf_fulltext') as pdf:
                with self.assertRaises(urllib.error.HTTPError): wd.fetch_fulltext(AID)
                pdf.assert_not_called()

    def test_missing_pdf_remains_unavailable(self):
        with patch.object(wd.urllib.request, 'urlopen', side_effect=[missing(), missing()]):
            with self.assertRaises(urllib.error.HTTPError): wd.fetch_fulltext(AID)

    def test_html_challenge_disguised_as_pdf_is_rejected(self):
        with patch.object(wd.urllib.request, 'urlopen', return_value=io.BytesIO(b'<html>captcha</html>')), patch.object(wd.subprocess, 'run') as parser:
            with self.assertRaises(ValueError): wd._pdf_fulltext(AID)
            parser.assert_not_called()

    def test_oversize_pdf_is_rejected_before_parsing(self):
        with patch.object(wd.urllib.request, 'urlopen', return_value=io.BytesIO(b'%PDF-' + b'x' * 25_000_000)), patch.object(wd.subprocess, 'run') as parser:
            with self.assertRaises(ValueError): wd._pdf_fulltext(AID)
            parser.assert_not_called()

    def test_wrong_id_missing_stamp_or_thin_text_is_rejected(self):
        for body in (STAMPED.replace(AID.encode(), b'2611.00001'), STAMPED.replace(b'arXiv:', b'Citation:'), b'arXiv:2611.13769v1 short'):
            with self.subTest(size=len(body)), patch.object(wd.urllib.request, 'urlopen', side_effect=[io.BytesIO(b'%PDF-source'), io.BytesIO(b'<html></html>')]), patch.object(wd.subprocess, 'run', return_value=extracted(body)):
                with self.assertRaises(ValueError): wd._pdf_fulltext(AID)

    def test_unstamped_pdf_binds_official_metadata_and_first_page_title(self):
        title = 'Research About Depth and Navigation'
        metadata = ('<meta name="citation_title" content="' + title + '">'
                    '<meta name="citation_arxiv_id" content="' + AID + '">'
                    '<meta name="citation_pdf_url" content="https://arxiv.org/pdf/' + AID + '">').encode()
        body = title.encode() + b'\n' + b'Methods and results ' * 300
        with patch.object(wd.urllib.request, 'urlopen', side_effect=[io.BytesIO(b'%PDF-source'), io.BytesIO(metadata)]), patch.object(wd.subprocess, 'run', return_value=extracted(body)):
            self.assertEqual(wd._pdf_fulltext(AID), (title, body.decode()))
        for bad in (metadata.replace(AID.encode(), b'2611.00001'), metadata.replace(title.encode(), b'Different Research About Other Things')):
            with patch.object(wd.urllib.request, 'urlopen', side_effect=[io.BytesIO(b'%PDF-source'), io.BytesIO(bad)]), patch.object(wd.subprocess, 'run', return_value=extracted(body)):
                with self.assertRaises(ValueError): wd._pdf_fulltext(AID)

    def test_parser_failure_and_timeout_are_not_silenced(self):
        for error in (subprocess.TimeoutExpired('pdftotext', 30), subprocess.CalledProcessError(1, 'pdftotext')):
            with patch.object(wd.urllib.request, 'urlopen', return_value=io.BytesIO(b'%PDF-source')), patch.object(wd.subprocess, 'run', side_effect=error):
                with self.assertRaises(type(error)): wd._pdf_fulltext(AID)

    def test_invalid_id_never_reaches_network(self):
        with patch.object(wd.urllib.request, 'urlopen') as fetch:
            with self.assertRaises(ValueError): wd.fetch_fulltext('../private')
            fetch.assert_not_called()

if __name__ == '__main__': unittest.main()
