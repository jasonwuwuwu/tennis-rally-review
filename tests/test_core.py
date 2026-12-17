"""Local smoke tests. All test points are synthetic. No user footage is required."""
import base64
import csv
import re
from unittest.mock import patch
import io
import sys
from pathlib import Path
import unittest
import tempfile
import json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import session
import spin
from broadcast import player_traces
from rebuild import extract
from downloads import attach_movie,download_name,ensure_movie
from draft import names

def tags():
    meta=dict(sourceSize=[1280,720],frames=150,origin=0.,bones=[],courts=[],angle='high',cuts=[0])
    return dict(fields=['练习','球员甲','球员乙','0','2.5','60'],date='',video='clip.mp4',
                bytes=5,analysis=meta,points=[],events=[])

def study(**extra):
    shot=dict(frame=20,side=0,type='正手',landing=[68,1,3.5],start=[0,24.5],speed=95,launch=1.)
    shot.update(extra)
    return session.frame_info(tags(),dict(only=True,shots=[shot]))

class ReportTests(unittest.TestCase):
    def test_empty(self):
        q=session.frame_info(tags())
        self.assertEqual((q['shots'],q['film']['clips'],q['film']['compare']),([],[],None))
        self.assertEqual(q['template'],'rally-cinema-3')

    def test_direct_download_is_separate_from_replay(self):
        with tempfile.TemporaryDirectory() as folder:
            src=Path(folder)/'src.mp4'
            html=Path(folder)/'report.html'
            movie=Path(folder)/'clip.mp4'
            dest=Path(folder)/'original.mp4'
            src.write_bytes(b'original');movie.write_bytes(b'movie'*180000)
            session.report(html,study(),src)
            self.assertTrue(attach_movie(html,movie,'球场"><script>test</script>.mp4'))
            code=html.read_bytes()
            self.assertIn(b'id="movieLink"',code)
            self.assertNotIn(b'<script>test</script>',code)
            parts=re.findall(rb'class="filmPart">([A-Za-z0-9+/=]+)</script>',code)
            self.assertEqual(len(parts),2)
            self.assertEqual(b''.join(map(base64.b64decode,parts)),movie.read_bytes())
            self.assertTrue(extract(html,dest))
            self.assertEqual(dest.read_bytes(),b'original')
            with self.assertRaises(ValueError):attach_movie(html,movie)
            self.assertEqual(html.read_bytes(),code)
            self.assertNotRegex(download_name('bad\n:/"<title>'),r'[\n/:<>"]')

    def test_large_movie_uses_sibling(self):
        with tempfile.TemporaryDirectory() as folder:
            html=Path(folder)/'report.html'
            movie=Path(folder)/'clip.mp4'
            movie.write_bytes(b'sample')
            session.report(html,study(),movie,False)
            with patch('downloads.LIMIT',1):self.assertFalse(attach_movie(html,movie))
            self.assertIn('data-file="clip.mp4"',html.read_text('utf8'))
            self.assertNotIn('class="filmPart">',html.read_text('utf8'))

    def test_no_fake_download_when_no_shots(self):
        with tempfile.TemporaryDirectory() as folder:
            meta=Path(folder)/'复盘数据.json'
            meta.write_text('{"shots":[]}',encoding='utf8')
            with self.assertRaises(ValueError):ensure_movie(Path(folder)/'report.html')
            self.assertFalse((Path(folder)/'精简版.mp4').exists())

    def test_same_shot(self):
        q=study()
        self.assertEqual(q['shots'][0]['speed'],q['film']['rows'][0]['kmh'])
        self.assertEqual(q['film']['rows'][0]['seconds'],.8)
        self.assertIsNone(q['shots'][0]['rpm'])
        self.assertEqual(q['film']['xyz'][68][2],.033)

    def test_excel_and_source(self):
        q=study(obs='=HYPERLINK(1)',rpm=[900,2100],rpmSource='test input')
        header,row=csv.reader(io.StringIO(session.table(q)))
        self.assertEqual(len(header),len(row))
        self.assertEqual(row[16:19],['900','2100','test input'])
        self.assertTrue(row[14].startswith("'="))
        self.assertEqual(q['shots'][0]['rpmMode'],'supplied')

    def test_reject_invalid_values(self):
        for v in [dict(rpm=400),dict(rpm=[3,1],rpmSource='x'),dict(rpm=-1,rpmSource='x'),
                  dict(rpm=float('nan'),rpmSource='x'),dict(speed=float('nan')),dict(frame=400)]:
            with self.assertRaises(ValueError):study(**v)
        with self.assertRaises(ValueError):session.frame_info(tags(),dict(timeTicks=[0,1]))

    def test_empty_landing_does_not_become_a_bounce(self):
        q=study(landing=None,world=[[0,25,1],[0,10,2]],airEnd=57,cross=.86)
        r=q['shots'][0]
        self.assertTrue(r['aerial'])
        self.assertEqual(r['b'],57)
        self.assertNotIn('bounce',q['film']['rows'][0])
        self.assertIsNone(r['speed'])
        self.assertIsNone(r['rpm'])

    def test_html_escape_and_embedded_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            video=Path(folder)/'sample.mp4'
            html=Path(folder)/'index.html'
            recovered=Path(folder)/'found.mp4'
            video.write_bytes(b'x'*900000)
            q=study(obs='</script><b>input</b>')
            session.report(html,q,video)
            markup=html.read_text('utf-8')
            self.assertNotIn('</script><b>input</b>',markup)
            for marker in ['id="broadcast"','id="proPitch"','id="rpmRange"','id="fullButton"']:
                self.assertIn(marker,markup)
            self.assertTrue(extract(html,recovered))
            self.assertEqual(recovered.read_bytes(),video.read_bytes())

    def test_do_not_estimate_from_interpolation(self):
        q=study()['shots'][0]
        balls={k:[200,300,1] for k in range(20,69)}
        v=spin.estimate(q,{},balls,([],[]),60,[0,33,6.5])
        self.assertIsNone(v['rpm'])
        self.assertIn('补线',v['rpmSource'])

    def test_cut_is_not_smoothed_across(self):
        feet={i:(.2 if i<15 else .8,.94)for i in range(30)}
        track=player_traces([feet,{}],[15],30,30,False)[0]
        self.assertAlmostEqual(track[14][1],.2)
        self.assertAlmostEqual(track[15][1],.8)

    def test_motion_time_and_video_time(self):
        edit=dict(timeScale=1.2,timeTicks=[i*1.2 for i in range(150)],shots=[
            dict(frame=20,side=0,type='正手',landing=[68,1,3.5],start=[0,24.5],speed=79,launch=1.)])
        r=session.frame_info(tags(),edit)['shots'][0]
        self.assertEqual(r['hit'],.33)
        self.assertEqual(r['duration'],.96)

    def test_reference_is_opt_in(self):
        t=tags()
        t['analysis']['frames']=854
        self.assertFalse(session.frame_info(t)['shots'])
        t['analysis']['reviewedPublicRally']=True
        s=session.frame_info(t)
        self.assertEqual(len(s['shots']),11)
        self.assertEqual(s['film']['compare'],[7,8])
        self.assertFalse(any(r['rpm'] for r in s['shots']))

if __name__=='__main__':unittest.main()

