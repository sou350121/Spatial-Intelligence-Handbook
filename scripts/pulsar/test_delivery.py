"""Offline delivery and recovery checks. No provider or source network access."""
import contextlib
import datetime as dt
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

import _llm
import collect
import rate
import report_slot
import run_daily
import run_dissection as rd
import run_weekly
import write_dissection as wd


class Delivery(unittest.TestCase):
    def test_withdrawn_id_neither_consumes_a_slot_nor_changes_history(self):
        with tempfile.TemporaryDirectory() as temp:
            atlas = Path(temp) / "atlas.jsonl"
            def row(aid):
                return json.dumps(dict(id=aid, axes={"problem":"VO"}, title="VO", rating="🔧"))
            old = row("2603.29383")
            atlas.write_text(old, encoding="utf-8")
            self.assertIsNone(wd.pick_candidate(atlas, set(), {}))
            original = old + "\n" + row("2608.25690")
            atlas.write_text(original, encoding="utf-8")
            self.assertEqual(wd.pick_candidate(atlas, set(), {})["id"], "2608.25690")
            self.assertEqual(atlas.read_text(encoding="utf-8"), original)

    def test_draft_compiler_distinguishes_syntax_from_tool_failure(self):
        with patch.object(rd.subprocess, 'run') as run:
            run.return_value = rd.subprocess.CompletedProcess([], 2, '{"line":3,"column":1}')
            self.assertEqual(rd.draft_issue('draft'), {"line":3, "column":1})
            run.return_value = rd.subprocess.CompletedProcess([], 0, '')
            self.assertIsNone(rd.draft_issue('draft'))
            run.return_value = rd.subprocess.CompletedProcess([], 1, '')
            with self.assertRaises(rd.subprocess.CalledProcessError):
                rd.draft_issue('draft')
            run.return_value = rd.subprocess.CompletedProcess([], 2, '{}')
            with self.assertRaises(ValueError):
                rd.draft_issue('draft')

    def setUp(self):
        env = patch.dict(os.environ, {"SPATIAL_BATCH_SHA256": ""})
        env.start()
        self.addCleanup(env.stop)

    def dissection(self, n, fetch=None, reject=False):
        rows = [dict(id=f'2610.{10000+i}', axes={}, rating='🔧', title='Offline title')
                for i in range(n)]
        stderr = io.StringIO()
        with patch.object(sys, 'argv', ['run_dissection', '--count', '3']), \
             patch.object(rd, 'get_env', return_value=''), \
             patch.object(rd, 'covered_ids', return_value=set()), \
             patch.object(rd, 'covered_repr', return_value={}), \
             patch.object(wd, 'pick_candidate', side_effect=rows+[None]), \
             patch.object(wd, 'fetch_fulltext', side_effect=fetch, return_value=('Title', 'text')), \
             patch.object(rd, 'classify_zone', return_value='foundations/feed-forward-3d') as classify, \
             patch.object(wd, 'call_qwen', return_value='bad draft') as model, \
             patch.object(wd, 'structural_guard', return_value=['missing gate']), \
             contextlib.redirect_stderr(stderr):
            rc = rd.main()
            self.assertEqual(classify.call_count, n if reject else 0)
            self.assertEqual(model.call_count, 3*n if reject else 0)
        return rc, stderr.getvalue()

    def test_no_candidate_is_distinct_from_three_source_failures(self):
        rc, log = self.dissection(0)
        self.assertEqual(rc, 0)
        self.assertIn('status=no_candidate', log)
        rc, log = self.dissection(3, urllib.error.URLError('offline'))
        self.assertNotEqual(rc, 0)
        self.assertIn('status=source_blocked', log)
        self.assertIn('unavailable=3', log)
        for aid in ('2610.10000', '2610.10001', '2610.10002'):
            self.assertIn(aid, log)

    def test_quality_rejections_do_not_claim_delivery(self):
        rc, log = self.dissection(1, reject=True)
        self.assertIn('status=quality_rejected', log)
        self.assertIn('rejected=1', log)
        self.assertNotIn('status=source_blocked', log)

    def test_timeout_can_only_preserve_previously_verified_work(self):
        for prefix, reason, retained in [
            ([], "timeout_exhausted", False), (["ok.md"], "timeout_exhausted", True),
            (["ok.md"], "http_402", False), (["ok.md"], "unparseable_json_body", False),
        ]:
            with self.subTest(reason=reason, retained=retained), \
                 patch.object(sys, "argv", ["run_dissection", "--count", "3"]), \
                 patch.object(rd, "covered_ids", return_value=set()), \
                 patch.object(rd, "covered_repr", return_value={}), \
                 patch.object(wd, "pick_candidate", side_effect=[{"id": str(i)} for i in range(3)]), \
                 patch.object(rd, "write_one", side_effect=prefix + [_llm.LLMError("deepseek: " + reason)]) as writer, \
                 contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
                if retained:
                    self.assertEqual(rd.main(), 0)
                    self.assertEqual(out.getvalue().strip(), "path=ok.md")
                    self.assertIn("writer_timeout", err.getvalue())
                else:
                    with self.assertRaises(_llm.LLMError):
                        rd.main()
                self.assertEqual(writer.call_count, len(prefix) + 1)

    def test_provider_error_is_not_a_source_skip(self):
        with self.assertRaises(_llm.LLMError):
            self.dissection(1, _llm.LLMError('deepseek: http_402'))

    def rate_batch(self, effects):
        papers = [dict(id=f'2610.{10000+i}', title='Title', abstract='Body') for i in range(3)]
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, 'argv', ['rate']), \
             patch.object(sys, 'stdin', io.StringIO(json.dumps(papers))), \
             patch.object(rate, 'get_env', return_value=''), \
             patch.object(rate, 'call_qwen', side_effect=effects) as call, \
             contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = rate.main()
        return rc, call.call_count, out.getvalue(), err.getvalue()

    def test_402_stops_batch_without_placeholder_or_partial_report(self):
        good = json.dumps({'rating':'🔧', 'reason':'valid'})
        for effects, count in [([_llm.LLMError('deepseek: http_402')], 1),
                               ([good, _llm.LLMError('deepseek: http_402')], 2)]:
            with self.subTest(count=count):
                rc, calls, out, err = self.rate_batch(effects)
                self.assertNotEqual(rc, 0)
                self.assertEqual(calls, count)
                self.assertEqual(out, '')
                self.assertIn('http_402', err)

    def test_invalid_ratings_are_never_synthesized_as_reference(self):
        for response in ['{}', 'not JSON', '{"rating":"bogus","reason":"x"}',
                         '{"rating":"🔧","reason":"   "}']:
            with self.subTest(response=response):
                rc, _, out, _ = self.rate_batch([response]*3)
                self.assertNotEqual(rc, 0)
                self.assertEqual(out, '')

    def test_timeout_does_not_trip_billing_breaker(self):
        good = json.dumps({'rating':'🔧', 'reason':'valid'})
        rc, calls, out, err = self.rate_batch([_llm.LLMError('deepseek: timeout_exhausted'), good, good])
        self.assertEqual(calls, 3)
        self.assertNotIn('http_402', err)
        self.assertNotIn('rating error', out)
        self.assertNotIn('📖', out)

    def test_healthy_ratings_keep_only_selected_papers(self):
        rc, calls, out, _ = self.rate_batch([json.dumps({'rating':r, 'reason':'valid'}) for r in ('🔧','❌','📖')])
        self.assertEqual((rc,calls), (0,3))
        self.assertEqual([r['rating'] for r in json.loads(out)], ['🔧','📖'])

    def test_recovery_checks_the_ordered_ids_before_the_first_call(self):
        ids = ['2610.10000','2610.10001','2610.10002']
        digest = lambda xs: hashlib.sha256('\n'.join(xs).encode()).hexdigest()
        good = json.dumps({'rating':'🔧', 'reason':'valid'})
        for invalid in (ids[::-1], ids[1:], ids + ['2610.99999']):
            with self.subTest(ids=invalid), patch.dict(os.environ, {'SPATIAL_BATCH_SHA256':digest(invalid)}):
                rc, calls, out, _ = self.rate_batch([good]*3)
                self.assertEqual((rc, calls, out), (1,0,''))
        with patch.dict(os.environ, {'SPATIAL_BATCH_SHA256':digest(ids)}):
            self.assertEqual(self.rate_batch([good]*3)[:2], (0,3))
            rc, calls, out, _ = self.rate_batch([good, '{}', good])
            self.assertEqual((rc,calls,out), (1,3,''))

    def test_recovery_requires_the_exact_official_edition_and_no_live_rss(self):
        items = ('<rss><channel><item><title>3D Gaussian Splatting</title>'
                 '<link>https://arxiv.org/abs/2612.12345</link>'
                 '<description>depth estimation</description></item></channel></rss>')
        with patch.dict(os.environ, {'SPATIAL_BATCH_SHA256':'a'*64}), \
             patch.object(collect,'today_str',return_value='2026-12-11'), \
             patch.object(collect,'load_seen',return_value={}), \
             patch.object(collect,'save_seen') as save, \
             patch.object(collect,'fetch_rss') as rss, \
             patch.object(collect,'fetch_announcement_xml',return_value=items) as edition:
            self.assertEqual([p['id'] for p in collect.collect_today()], ['2612.12345'])
            self.assertEqual([c.args for c in edition.call_args_list],
                             [(cat,dt.date(2026,12,11)) for cat in collect.ARXIV_FEEDS])
            edition.return_value = '<rss/>'
            with self.assertRaises(ValueError): collect.collect_today()
            save.assert_not_called()
            rss.assert_not_called()

    def test_verified_holiday_requires_all_current_official_channels(self):
        day = '2026-12-28'
        now = dt.datetime.fromisoformat('2026-12-28T11:00:00+00:00')
        feeds = {k: f'<rss><channel><title>{k} updates on arXiv.org</title>'
                 f'<link>{v}</link><pubDate>Mon, 28 Dec 2026 00:00:00 -0500</pubDate>'
                 '<lastBuildDate>Mon, 28 Dec 2026 05:00:02 +0000</lastBuildDate>'
                 '</channel></rss>' for k, v in collect.ARXIV_FEEDS.items()}
        check = lambda items: collect.verified_deferral(day, items, now=now)
        self.assertTrue(check(feeds))
        self.assertFalse(check({}))
        self.assertFalse(check(dict(list(feeds.items())[1:])))
        self.assertFalse(collect.verified_deferral('2026-12-29', feeds, now=now))
        self.assertFalse(collect.verified_deferral(day, feeds, now=now + dt.timedelta(hours=14)))
        body = feeds['cs.RO']
        for bad in ('', '<rss/>', feeds['cs.AI'], body.replace('28 Dec', '25 Dec'),
                    body.replace('05:00:02', '04:59:59'), body.replace('05:00:02', '13:00:00'),
                    body.replace('rss.arxiv.org', 'example.org'), body.replace('pubDate', 'other'),
                    body.replace('</channel>', '<item/></channel>')):
            with self.subTest(bad=bad):
                self.assertFalse(check({**feeds, 'cs.RO': bad}))
        with patch.object(collect, 'today_str', return_value=day), \
             patch.object(collect, 'fetch_rss', side_effect=list(feeds.values())), \
             patch.object(collect, 'load_seen', return_value={}), \
             patch.object(collect, 'verified_deferral', return_value=True) as verify, \
             patch.object(collect, 'fetch_announcement_xml') as fallback:
            self.assertEqual(collect.collect_today(), [])
            verify.assert_called_once_with(day, feeds)
            fallback.assert_not_called()

    def test_only_completed_ratings_are_saved_after_successful_post(self):
        batch = [{'id':str(i)} for i in range(81)]
        rated = [{'id':'0','rating':'⚡'}, {'id':'1','rating':'❌'}]
        for code, dry in [(0,False),(1,False),(0,True)]:
            with self.subTest(post=code,dry=dry), \
                 patch.object(run_daily,'run_stage',side_effect=[(0,json.dumps(batch)),(0,json.dumps(rated)),(code,'')]) as run, \
                 patch.object(run_daily,'is_dry_run',return_value=dry), \
                 patch.object(run_daily,'today_str',return_value='2026-12-11'), \
                 patch.object(collect,'load_seen',return_value={'old':'2026-12-10'}), \
                 patch.object(collect,'save_seen') as save:
                self.assertEqual(run_daily.main(),code)
                self.assertEqual(json.loads(run.call_args.kwargs['stdin']),rated[:1])
                if code or dry:
                    save.assert_not_called()
                else:
                    save.assert_called_once_with({'old':'2026-12-10','0':'2026-12-11','1':'2026-12-11'})

    def test_report_slot_rejects_wrong_days_injection_and_unpaired_digests(self):
        today = dt.date(2026,12,12)
        digest = 'b'*64
        resolve = report_slot.resolve
        self.assertEqual(resolve('daily','2026-12-11',digest,today)[1], 'reports/spatial-daily/2026-12-11.md')
        self.assertEqual(resolve('weekly','2026-12-11','',today)[1], 'reports/weekly/2026-W50.md')
        self.assertEqual(resolve('daily','','',today)[0],today)
        for kind, day, value in [('daily','2026-12-11',''),('daily','',digest),
                                 ('daily','2026-12-11\nENV=danger',digest),('daily','2026-12-12',digest),
                                 ('daily','2026-12-14',digest),('weekly','2026-12-10',''),
                                 ('weekly','2026-12-11',digest)]:
            with self.subTest(day=day), self.assertRaises(ValueError): resolve(kind,day,value,today)

    def test_only_remote_readback_can_close_a_new_publication_alert(self):
        for kind in ('daily','weekly','dissection'):
            body = (rd.REPO/'.github/workflows'/f'pulsar-spatial-{kind}.yml').read_text(encoding='utf-8')
            self.assertIn("steps.publish.outputs.published == 'true'",body)
            self.assertLess(body.index('git merge-base --is-ancestor HEAD FETCH_HEAD'),
                            body.index('echo "published=true"'))
            self.assertLess(body.index('git diff --exit-code HEAD FETCH_HEAD'),
                            body.index('echo "published=true"'))

    def test_weekly_without_daily_evidence_does_not_report_success(self):
        with tempfile.TemporaryDirectory() as d, \
             patch.object(run_weekly,'WEEKLY_DIR',Path(d)), \
             patch.object(run_weekly,'today_str',return_value='2026-12-11'), \
             patch.object(run_weekly,'collect_week',return_value=([],[])), \
             patch.object(run_weekly,'call_qwen') as model:
            self.assertNotEqual(run_weekly.main(), 0)
            model.assert_not_called()


if __name__ == '__main__':
    unittest.main()
