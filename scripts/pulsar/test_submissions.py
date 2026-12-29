"""Offline tests for the official submission fallback."""
import datetime as dt
import os
import unittest
from unittest.mock import patch

import _arxiv_submissions as api
import collect
import post

DAY = dt.date(2026, 12, 29)
START = dt.datetime(2026, 12, 28, tzinfo=dt.timezone.utc)
END = START + dt.timedelta(hours=32)
ENTRY = """<entry><id>http://arxiv.org/abs/2612.12345v1</id>
<title>Gaussian Splatting</title><summary>3D reconstruction</summary>
<author><name>Example</name></author><category term="cs.RO"/>
<category term="cs.CV"/><arxiv:primary_category term="cs.CV"/>
<link href="https://arxiv.org/abs/2612.12345v1" rel="alternate"/>
<published>2026-12-28T08:00:00Z</published><updated>2026-12-28T08:00:00Z</updated></entry>"""
BODY = """<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom"
xmlns:o="http://a9.com/-/spec/opensearch/1.1/">
<title>arXiv Query: search_query=(cat:cs.RO OR cat:cs.CV) AND submittedDate:"202612280000 TO 202612290800"&amp;id_list=&amp;start=0&amp;max_results=2000</title>
<o:totalResults>1</o:totalResults><o:itemsPerPage>2000</o:itemsPerPage><o:startIndex>0</o:startIndex>
""" + ENTRY + "</feed>"


def parse(s=BODY):
    return api.parse_feed(s.encode(), ["cs.RO", "cs.CV"], START, END, END + dt.timedelta(minutes=1))


class Submissions(unittest.TestCase):
    def test_valid_and_report(self):
        rows, proof = parse()
        self.assertEqual((len(rows), proof["total"]), (1, 1))
        self.assertEqual(rows[0]["categories"], ["cs.RO", "cs.CV"])
        self.assertEqual(rows[0]["id"], "2612.12345")
        text = post.build_markdown(rows, str(DAY))
        self.assertIn("非公告日期", text)
        self.assertIn("2026-12-28 UTC", text)
        self.assertIn("https://arxiv.org/abs/2612.12345v1", text)

    def test_bad_batch_rejected(self):
        for old, new in [("202612280000", "202612270000"), ("Results>1", "Results>2"),
                         ("Index>0", "Index>1"), ("12345v1\"", "12345v2\""),
                         ("2026-12-28T", "2026-12-27T"), ("2026-12-28T08", "2026-12-29T09"),
                         ("<updated>2026", "<updated>2025"), ('term="cs.CV"', 'term="bad"'),
                         ("cs.RO\"/>", "cs.GR\"/>"), ("3D reconstruction", ""),
                         ("Example", ""), ("Gaussian Splatting", "Withdrawn"), (ENTRY, "")]:
            xml = BODY.replace(old, new)
            if "term" in old or old == 'cs.RO"/>':
                xml = xml.replace('term="cs.RO"', 'term="cs.GR"').replace('term="cs.CV"', 'term="bad"')
            with self.subTest(old=old), self.assertRaises(ValueError):
                parse(xml)
        with self.assertRaises(ValueError):
            parse(BODY.replace("Results>1", "Results>2").replace(ENTRY, ENTRY + ENTRY))

    def test_historical_and_digest_replay_never_call_search(self):
        with patch.object(api, "urlopen") as request:
            with self.assertRaises(ValueError):
                api.fetch_submissions(["cs.RO"], dt.date(2020, 1, 1))
            with patch.dict(os.environ, {"SPATIAL_BATCH_SHA256": "a" * 64}), self.assertRaises(ValueError):
                api.fetch_submissions(["cs.RO"], (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)).date())
            request.assert_not_called()

    def test_preserves_filters_and_seen(self):
        with patch.dict(os.environ, {"SPATIAL_BATCH_SHA256": ""}), \
             patch.object(collect, "today_str", return_value=str(DAY)), \
             patch.object(collect, "fetch_rss", return_value="<rss><channel/></rss>"), \
             patch.object(collect, "fetch_announcement_xml") as edition, \
             patch.object(collect, "fetch_submissions", return_value=parse()) as search, \
             patch.object(collect, "load_seen", return_value={}) as seen:
            edition.side_effect = ValueError("arXiv cs.RO edition is incomplete")
            with self.assertRaises(ValueError):
                collect.collect_today()
            search.assert_not_called()
            edition.side_effect = ValueError("arXiv cs.RO has no verified edition for 2026-12-28")
            self.assertEqual(len(collect.collect_today()), 1)
            search.assert_called_once_with(list(collect.ARXIV_FEEDS), DAY)
            with patch.object(collect, "fails_keyword_c", return_value=True):
                self.assertEqual(collect.collect_today(), [])
            seen.return_value = {"2612.12345": "2026-12-28"}
            self.assertEqual(collect.collect_today(), [])


if __name__ == "__main__":
    unittest.main()
