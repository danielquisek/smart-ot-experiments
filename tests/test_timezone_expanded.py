"""Fixed-offset quarter-hour coverage with native shaping."""
from datetime import datetime,timedelta
from pathlib import Path
import sys,tempfile,unittest
from fontTools.ttLib import TTFont
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"experiments/timezone")]
from test_layout_assets import Shaper
from build_timezone import ZONES,OFFSETS,MINUTES,annotation
class TimezoneExpanded(unittest.TestCase):
    def test_all_forms_rollover_and_guards(self):
        forms={}
        for zone,targets in ZONES.items():
            for hour in range(24):
                for minute in MINUTES:
                    for raw in sorted({f"{hour}:{minute:02d} {zone}",f"{hour:02d}:{minute:02d} {zone}"}):
                        forms[raw]=len(forms)
                    origin=datetime(2026,1,1,hour,minute)
                    expect=[]
                    for target in targets:
                        t=origin+timedelta(minutes=OFFSETS[target]-OFFSETS[zone])
                        delta=(t.date()-origin.date()).days
                        expect.append(t.strftime("%H:%M")+f" {target}"+(" +1d" if delta>0 else " -1d" if delta<0 else ""))
                    self.assertEqual(annotation(hour,zone,minute)," · ".join(expect))
        self.assertEqual(len(forms),816)
        with tempfile.TemporaryDirectory() as tmp:
            web=Path(tmp)/"tz.ttf"
            with TTFont(ROOT/"fonts/SmartOT-Timezone.woff2") as f:f.flavor=None;f.save(web)
            for path in (ROOT/"fonts-ttf/SmartOT-Timezone.ttf",web):
                with Shaper(path) as s:
                    for text,idx in forms.items():
                        self.assertTrue(any(g.endswith(f".tz{idx}") for g in s.glyphs(text+" ")),text)
                    for text in ("x14:15 CET ","é14:15 CET ","_14:15 CET ","114:15 CET ",
                                 "12:14:15 CET ","14:15:00 CET ","14:15 CETx ","14:15 CET_ ",
                                 "14:17 CET ","24:00 CET ","14:15 CET","14:15 EST "):
                        self.assertFalse(any(".tz" in g for g in s.glyphs(text)),text)
        print(f"Verified all {len(forms)} timezone form triggers in both assets.")
if __name__=="__main__":unittest.main()
