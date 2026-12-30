#!/usr/bin/env python3
"""Exercise the real Smart Fonts playground through its own share URLs.

Run after: pip install playwright==1.66.1 Pillow==12.1.1
            python -m playwright install --with-deps chromium firefox webkit
    python tests/playwright_browser_qa.py --browser chromium --out browser-qa/chromium

All registry entries are loaded, rendered, toggled and edited. Linux WebKit
is deliberately labelled a surrogate: it is not native Safari or an iPhone.
"""
import argparse
from pathlib import Path
import re
import sys
from time import perf_counter
import traceback

from playwright.sync_api import sync_playwright
from browser_qa_common import (ROOT, REGISTRY, BY_SLUG, CAPS_JS, EDGE_CASES,
    PALETTE_SLUGS, MOBILE_SLUGS, serve, expected_variant, font_tables,
    font_palette, compare_png, assert_ok, write_report)

WAIT_FRAME = """() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))"""


class BrowserQA:
    def __init__(self, browser_name, page, directory, report, url):
        self.name=browser_name; self.page=page; self.out=directory
        self.report=report; self.url=url; self.editor=page.locator("#editor")
        self.toggle=page.locator("#calt"); self.local_requests=set()
        page.on("pageerror", lambda exc: report["page_errors"].append(str(exc)))
        page.on("response", self._response)
        page.on("requestfailed", self._request_failed)

    def _response(self, response):
        if not response.url.startswith(self.url): return
        if response.status >= 400:
            self.report["http_errors"].append({"url":response.url.removeprefix(self.url),
                                               "status":response.status})
        elif "/fonts/" in response.url or "/fonts-ttf/" in response.url:
            self.local_requests.add(response.url.removeprefix(self.url).split("?")[0])

    def _request_failed(self, request):
        if request.url.startswith(self.url):
            self.report["request_failures"].append({"url":request.url.removeprefix(self.url),
                                                    "error":request.failure})

    def wait_frame(self):
        self.page.evaluate(WAIT_FRAME)

    def home(self):
        self.page.goto(self.url, wait_until="domcontentloaded", timeout=25000)
        self.page.locator("#home .home-sample").first.wait_for()
        assert_ok(self.page.locator("#home .home-sample").count() == len(REGISTRY),
                  "Home does not show all registry entries")
        self.caps=self.page.evaluate(CAPS_JS)
        self.report["capabilities"]=self.caps
        reshape=self.page.evaluate("()=>typeof BLINK_EDIT_RESHAPE!=='undefined' && BLINK_EDIT_RESHAPE")
        self.report["blink_edit_reshape"]=reshape
        assert_ok(reshape==(self.name=="chromium"),"Blink edit workaround branch mismatch; check real UA")
        warnings={}
        for slug in ("animated-svg","gradients","variable-colr","phonics"):
            e=BY_SLUG[slug]; card=self.page.locator(".home-item").filter(
                has=self.page.locator(f'[data-slug="{slug}"]'))
            warning=card.locator(".browser-warning")
            _,expected=expected_variant(e["name"],self.caps)
            actual=warning.first.text_content() if warning.count() else ""
            assert_ok(actual==expected, f"Home badge for {slug}: {actual!r}, expected {expected!r}")
            warnings[slug]=actual
        self.report["home"]={"count":len(REGISTRY),"badges":warnings}

    def open(self, e, *, fresh=False):
        target=self.url+"#"+e["slug"]
        if fresh and self.page.url == target:
            self.page.reload(wait_until="domcontentloaded", timeout=25000)
        elif self.page.url != target:
            # Browser navigation through the exact share URL; no call to
            # application internals, and hash-only navigation stays cheap.
            self.page.goto(target, wait_until="domcontentloaded", timeout=25000)
        self.page.wait_for_function("(name) => document.querySelector('#expName').textContent === name && document.body.classList.contains('detail')",arg=e["name"])
        self.toggle.check()
        self.editor.fill(e["sample"])
        self.editor.evaluate("(e) => { e.blur(); e.scrollTop=0; }")
        # No text parser is inserted: the actual FontFace is selected,
        # loaded and used in the real textarea by the app.
        family=f'SmartOT-{e["name"]}'
        load=self.page.evaluate("""async ({family,text}) => {
            const faces = await document.fonts.load('32px "'+family+'"',text);
            return faces.map(x=>({family:x.family,status:x.status}));
        }""", {"family":family,"text":e["sample"]})
        assert_ok(load and all(f["status"]=="loaded" for f in load),f"{family} FontFace did not load: {load!r}")
        self.page.wait_for_function("() => document.querySelector('#paletteNote').textContent !== 'Loading palette…'")
        self.page.evaluate('async()=>{await document.fonts.ready;}')
        self.wait_frame()
        assert_ok(family in self.editor.evaluate("(e) => getComputedStyle(e).fontFamily"),"editor lost specimen font")
        file,warning=expected_variant(e["name"],self.caps)
        css=self.page.evaluate("""(family) => Array.from(document.styleSheets).flatMap(s => {
            try { return Array.from(s.cssRules); } catch { return []; }
        }).filter(r => r.style && (r.style.getPropertyValue('font-family')||'').includes(family))
          .map(r=>r.cssText).filter(t=>t.includes('@font-face'))""",family)
        assert_ok(any(f"fonts/{file}.woff2" in line for line in css),f"Wrong @font-face source: {css!r}")
        badge=self.page.locator("#expBrowserWarning")
        actual=badge.text_content() if badge.is_visible() else ""
        assert_ok(actual==warning,f"detail badge {actual!r}, expected {warning!r}")
        assert_ok(self.editor.input_value()==e["sample"],"specimen plain text changed during selection")
        ttf=ROOT/"fonts-ttf"/(file+".ttf")
        palette=font_palette(ttf.read_bytes())
        assert_ok(self.page.locator("#pickers input").count()==(len(palette) if len(palette)<=24 else 0),
                  f"Palette controls don't match actual CPAL count {len(palette)}")
        return file,warning,palette

    def snapshot(self):
        # The switch overlays the editor's top-right padding. Hide only that
        # sibling while taking a screenshot: including its knob makes every
        # calt toggle look like a glyph change. Keep the entire editor intact.
        overlay=self.page.locator(".editor-wrap .switch")
        visibility=overlay.evaluate("(e)=>{const v=e.style.visibility;e.style.visibility='hidden';return v;}")
        try:
            self.editor.evaluate("(e) => {e.blur();e.scrollTop=0;e.scrollLeft=0;}")
            self.wait_frame()
            return self.editor.screenshot(animations="disabled",caret="hide",timeout=12000)
        finally:
            overlay.evaluate("(e,v)=>{e.style.visibility=v;}",visibility)

    # These four demos intentionally shrink the literal calt-off view.
    # Hold the off screenshot at the *same* size as the genuine on
    # screenshot so a malformed-input check measures glyph differences,
    # not a CSS presentation choice. Never change the on snapshot.
    SIZE_SWITCH_SLUGS={"pixelcanvas","turtle","nonogram","word-search"}
    def _literal_snapshot(self,slug,element,snapshot,on_size):
        if slug not in self.SIZE_SWITCH_SLUGS:
            return snapshot()
        old=element.evaluate("(e,size)=>{const v=e.style.fontSize;e.style.fontSize=size;return v;}",on_size)
        try:
            return snapshot()
        finally:
            element.evaluate("(e,v)=>{e.style.fontSize=v;}",old)

    def text_roundtrip(self, text):
        self.editor.focus()
        self.editor.evaluate("(e) => e.setSelectionRange(e.value.length,e.value.length)")
        self.editor.press("Space")
        assert_ok(self.editor.input_value()==text+" ","live space did not append to underlying text")
        self.editor.press("Backspace")
        assert_ok(self.editor.input_value()==text,"backspace did not restore underlying text")

    def record_failure(self, name, exc, record=None):
        msg=f"{name}: {type(exc).__name__}: {exc}"
        self.report["failures"].append(msg)
        print("FAIL",msg,flush=True)
        if record is not None: record["error"]=msg
        try: self.page.screenshot(path=self.out/(re.sub(r"[^a-zA-Z0-9_-]+","-",name)+".png"),animations="disabled")
        except Exception: pass

    def visual_flag(self, name, reason, before=None, after=None):
        self.report["visual_findings"].append({"test":name,"finding":reason})
        print("VISUAL FINDING",name,reason,flush=True)
        safe=re.sub(r"[^a-zA-Z0-9_-]+","-",name)
        if before is not None: (self.out/(safe+"-before.png")).write_bytes(before)
        if after is not None: (self.out/(safe+"-after.png")).write_bytes(after)

    def all_specimens(self, all_live=False):
        for e in REGISTRY:
            slug=e["slug"]; rec={"slug":slug,"name":e["name"]}
            self.report["specimens"].append(rec)
            try:
                file,warning,palette=self.open(e); rec.update({"variant":file,"badge":warning,"palette_count":len(palette)})
                on=self.snapshot()
                self.toggle.uncheck()
                assert_ok(self.editor.input_value()==e["sample"],"calt off modified plain text")
                assert_ok('"calt" 0' in self.editor.evaluate("(e)=>e.style.fontFeatureSettings"),"calt did not disable")
                raw=self.snapshot(); diff=compare_png(on,raw)
                rec["calt_delta"]=diff
                if not diff["changed"] and slug!="variable-colr":
                    self.visual_flag(slug,"no visible calt-on/off difference in supplied sample",on,raw)
                self.toggle.check()
                self.text_roundtrip(e["sample"])
                restored=self.snapshot(); rec["typing_roundtrip"]=True
                animated=(slug=="animated-svg" and warning=="")
                if not animated:
                    rec["restored_delta"]=compare_png(on,restored)
                    if rec["restored_delta"]["changed"]:
                        self.visual_flag(slug+"-typing","same raw input did not restore identical rendered pixels after typing/backspace",on,restored)
                else:
                    # An animated font has non-static pixels by design.
                    rec["restored_delta"]="not comparable for animated SVG"
                    self.page.wait_for_timeout(270)
                    rec["animation_delta"]=compare_png(restored,self.snapshot())
                    if not rec["animation_delta"]["changed"]:
                        self.visual_flag(slug+"-animation","no animation frame change detected despite reported SVG animation capability")
                if all_live:
                    if animated:
                        rec["all_live"]={"status":"not pixel-comparable: genuinely animated font"}
                    else:
                        # Independent from the already-tested append/backspace
                        # roundtrip: enter the entire exact published specimen
                        # as native keyboard edits and compare actual ink to the
                        # original fresh batch render, in both calt states.
                        self.toggle.check()
                        started=perf_counter()
                        self.editor.fill("")
                        for ch in e["sample"]:
                            self.page.keyboard.insert_text(ch)
                        elapsed=perf_counter()-started
                        assert_ok(self.editor.input_value()==e["sample"],"whole-specimen live input changed raw text")
                        live_on=self.snapshot()
                        self.toggle.uncheck();live_off=self.snapshot()
                        self.toggle.check();live_restored=self.snapshot()
                        comparison={
                            "status":"checked",
                            "chars":len(e["sample"]),
                            "typing_wall_seconds":round(elapsed,3),
                            "live_vs_fresh_on":compare_png(live_on,on),
                            "live_vs_fresh_off":compare_png(live_off,raw),
                            "live_calt_delta":compare_png(live_on,live_off),
                            "toggle_restore_delta":compare_png(live_on,live_restored)
                        }
                        rec["all_live"]=comparison
                        for kind,before,after in (
                            ("live_vs_fresh_on",live_on,on),
                            ("live_vs_fresh_off",live_off,raw),
                            ("toggle_restore_delta",live_on,live_restored)):
                            if comparison[kind]["changed"]:
                                self.visual_flag(slug+"-whole-"+kind,
                                    "Whole specimen live typing differs from fresh rendering or toggle restoration",before,after)
                rec["status"]="checked"
            except Exception as exc:
                self.record_failure(slug,exc,rec)
            print(f"{slug}: {rec.get('status','FAILED')}",flush=True)
            write_report(self.out,self.report) # preserve partial evidence even on runner timeout

    def edges(self, edge_cases=EDGE_CASES):
        for slug,cases in edge_cases.items():
            for i,(text,expected,label) in enumerate(cases):
                rec={"slug":slug,"input":text,"case":label,"expect_difference":expected}
                self.report["edges"].append(rec)
                try:
                    self.open(BY_SLUG[slug])
                    # First reproduce the original rapid per-character
                    # insertion, then insert with a paint between edits.
                    # Both paths use the actual textarea keyboard input.
                    self.editor.fill("")
                    for ch in text:
                        self.page.keyboard.insert_text(ch)
                    assert_ok(self.editor.input_value()==text,"typed text differs")
                    a=self.snapshot()
                    on_size=self.editor.evaluate("(e)=>getComputedStyle(e).fontSize")
                    self.toggle.uncheck();b=self._literal_snapshot(slug,self.editor,self.snapshot,on_size)
                    rec["delta"]=compare_png(a,b)
                    self.toggle.check()
                    after_toggle=self.snapshot()
                    rec["toggle_restore_delta"]=compare_png(a,after_toggle)
                    self.editor.fill("")
                    for ch in text:
                        self.page.keyboard.insert_text(ch)
                        self.wait_frame()
                    assert_ok(self.editor.input_value()==text,"paced typed text differs")
                    paced_on=self.snapshot()
                    self.toggle.uncheck();paced_off=self._literal_snapshot(slug,self.editor,self.snapshot,on_size)
                    rec["paced_delta"]=compare_png(paced_on,paced_off)
                    self.toggle.check()
                    # Independent reference: fresh document, loaded font,
                    # whole string inserted in one edit. This differentiates
                    # a stale incremental run from a font or browser-wide
                    # rendering problem. Compare both calt states.
                    self.open(BY_SLUG[slug],fresh=True)
                    self.editor.fill(text)
                    assert_ok(self.editor.input_value()==text,"batch text differs")
                    fresh_on=self.snapshot()
                    self.toggle.uncheck();fresh_off=self._literal_snapshot(slug,self.editor,self.snapshot,on_size)
                    rec["fresh_delta"]=compare_png(fresh_on,fresh_off)
                    rec["live_vs_fresh_on"]=compare_png(a,fresh_on)
                    rec["live_vs_fresh_off"]=compare_png(b,fresh_off)
                    rec["paced_vs_fresh_on"]=compare_png(paced_on,fresh_on)
                    rec["paced_vs_fresh_off"]=compare_png(paced_off,fresh_off)
                    if rec["paced_delta"]["changed"]!=expected:
                        self.visual_flag(f"{slug}-edge-{i}-paced",f"{label}: paced input expected visible calt delta {expected}",paced_on,paced_off)
                    if rec["paced_vs_fresh_on"]["changed"]:
                        self.visual_flag(f"{slug}-edge-{i}-paced-typing",f"{label}: paced calt-on differs from fresh calt-on",paced_on,fresh_on)
                    if rec["paced_vs_fresh_off"]["changed"]:
                        self.visual_flag(f"{slug}-edge-{i}-paced-literal",f"{label}: paced calt-off differs from fresh calt-off",paced_off,fresh_off)
                    if rec["fresh_delta"]["changed"]!=expected:
                        self.visual_flag(f"{slug}-edge-{i}-fresh",f"{label}: fresh input expected visible calt delta {expected}",fresh_on,fresh_off)
                    if rec["delta"]["changed"]!=expected:
                        self.visual_flag(f"{slug}-edge-{i}-live",f"{label}: incremental input expected visible calt delta {expected}",a,b)
                    if rec["live_vs_fresh_on"]["changed"]:
                        self.visual_flag(f"{slug}-edge-{i}-typing",f"{label}: live calt-on differs from fresh calt-on",a,fresh_on)
                    if rec["live_vs_fresh_off"]["changed"]:
                        self.visual_flag(f"{slug}-edge-{i}-literal",f"{label}: live calt-off differs from fresh calt-off",b,fresh_off)
                    # Toggle restoration is useful diagnosis, but does not
                    # substitute for matching an independently shaped run.
                    if rec["toggle_restore_delta"]["changed"]:
                        self.visual_flag(f"{slug}-edge-{i}-toggle",f"{label}: toggling calt changed original live-on rendering",a,after_toggle)
                    self.toggle.check()
                    self.text_roundtrip(text)
                    rec["text_roundtrip"]=True
                    if slug=="data-plot":
                        assert_ok(self.page.locator("#dataPlotDownload").is_visible(),"DataPlot download not available")
                        assert_ok(self.page.locator("#plotWidth,#plotWeight").count()==0,"DataPlot has unexpected axes controls")
                    rec["status"]="checked"
                except Exception as exc:self.record_failure(f"{slug}-edge-{i}",exc,rec)

    def _home_editor(self,slug):
        # A fresh document prevents homeState or a pre-existing shaped run
        # from influencing the independent reference.
        self.page.goto(self.url,wait_until="domcontentloaded",timeout=25000)
        self.page.reload(wait_until="domcontentloaded",timeout=25000)
        sample=self.page.locator(f'.home-sample[data-slug="{slug}"]')
        sample.wait_for()
        sample.scroll_into_view_if_needed()
        family="SmartOT-"+BY_SLUG[slug]["name"]
        faces=self.page.evaluate("""async ({family,text})=>{
            const f=await document.fonts.load('32px "'+family+'"',text);
            return f.map(x=>x.status);
        }""",{"family":family,"text":BY_SLUG[slug]["sample"]})
        assert_ok(faces and all(x=="loaded" for x in faces),"home FontFace not loaded")
        self.page.wait_for_function(
            "([slug,family])=>getComputedStyle(document.querySelector('.home-sample[data-slug='+JSON.stringify(slug)+']')).fontFamily.includes(family)",
            arg=[slug,family])
        toggle=sample.locator("..").locator(".home-toggle input")
        toggle.check()
        self.wait_frame()
        return sample,toggle

    def _home_snapshot(self,sample):
        overlay=sample.locator("..").locator(".home-toggle")
        saved=overlay.evaluate("(e)=>{const v=e.style.visibility;e.style.visibility='hidden';return v;}")
        try:
            sample.evaluate("(e)=>{e.blur();e.scrollTop=0;e.scrollLeft=0;}")
            self.wait_frame()
            return sample.screenshot(animations="disabled",caret="hide",timeout=12000)
        finally:
            overlay.evaluate("(e,v)=>{e.style.visibility=v;}",saved)

    def home_edges(self, extra=False):
        # The Home card is contenteditable, unlike the detail textarea.
        # Test all former failing positives and all malformed controls
        # independently; do not infer Home semantics from detail success.
        self.report["home_edges"]=[]
        cases={slug:EDGE_CASES[slug] for slug in ("rounder","expiry","wordle","data-plot")}
        if extra:cases.update(self.new_edge_cases())
        for slug,rows in cases.items():
            for i,(text,expected,label) in enumerate(rows):
                rec={"slug":slug,"input":text,"case":label,"expect_difference":expected}
                self.report["home_edges"].append(rec)
                name=f"home-{slug}-{i}"
                try:
                    sample,toggle=self._home_editor(slug)
                    sample.fill("")
                    for ch in text:
                        self.page.keyboard.insert_text(ch)
                    rec["live_raw"]=sample.text_content()
                    a=self._home_snapshot(sample)
                    on_size=sample.evaluate("(e)=>getComputedStyle(e).fontSize")
                    toggle.uncheck();b=self._literal_snapshot(slug,sample,lambda:self._home_snapshot(sample),on_size)
                    toggle.check();restored=self._home_snapshot(sample)
                    sample,toggle=self._home_editor(slug)
                    sample.fill(text)
                    rec["fresh_raw"]=sample.text_content()
                    fresh_on=self._home_snapshot(sample)
                    toggle.uncheck();fresh_off=self._literal_snapshot(slug,sample,lambda:self._home_snapshot(sample),on_size)
                    rec["live_delta"]=compare_png(a,b)
                    rec["fresh_delta"]=compare_png(fresh_on,fresh_off)
                    rec["live_vs_fresh_on"]=compare_png(a,fresh_on)
                    rec["live_vs_fresh_off"]=compare_png(b,fresh_off)
                    rec["toggle_restore_delta"]=compare_png(a,restored)
                    # Verify text separately from rendering; in particular
                    # don't silently normalize a contenteditable NBSP.
                    assert_ok(rec["live_raw"]==text and rec["fresh_raw"]==text,
                              f"raw contenteditable mismatch: {rec['live_raw']!r}, {rec['fresh_raw']!r}, expected {text!r}")
                    for suffix,delta,want,before,after in (
                        ("live",rec["live_delta"],expected,a,b),
                        ("fresh",rec["fresh_delta"],expected,fresh_on,fresh_off),
                        ("typing",rec["live_vs_fresh_on"],False,a,fresh_on),
                        ("literal",rec["live_vs_fresh_off"],False,b,fresh_off),
                        ("toggle",rec["toggle_restore_delta"],False,a,restored)):
                        if delta["changed"]!=want:
                            self.visual_flag(f"{name}-{suffix}",f"{label}: {suffix} expected visual difference {want}",before,after)
                    rec["status"]="checked"
                except Exception as exc:self.record_failure(name,exc,rec)

    def new_edge_cases(self):
        # All positive and negative contracts below were first verified
        # through actual HarfBuzz shaping of the committed TTF. The
        # literal snapshot holds font size constant for size-switch demos;
        # positive and negative contracts therefore compare actual glyphs.
        cases={
            "carry":[("add[5+7]",True,"bounded carry"),("add[5+77]",False,"unequal width")],
            "pathwriter":[("path[Hello ↗world ↘again]",True,"path changes direction"),("path[Hello ↗]",False,"trailing arrow")],
            "equation":[("sqrt(x^2+y^2)",True,"root group"),("sqrt(x",False,"unclosed group without script")],
            "nested":[("x = ([a + b})]",True,"malformed stack marked"),("abc",False,"literal ordinary text")],
            "circuit":[("AND(1,0)>NOT()>OR(1)",True,"chained gate"),("AND(1,2)",False,"invalid digit")],
            "rewrite":[("rewrite[/>-|2026/12/30]",True,"replacement"),("rewrite[/>-|2026/12/30",False,"unclosed replacement")],
            "nonogram":[("nono[01010/11111/10101/11111/01010]",True,"5x5 clues"),("nono[01010/11111/10101/11111/0101]",False,"short last row")],
            "word-search":[("find[CAT]:CATX/ABCT/TAXA/XCAT",True,"listed term and grid"),("find[CAT]:CATX/ABCT/TAXA/XCA",False,"short last row")],
            "turtle":[("turtle[FFLFRF]",True,"closed route"),("turtle[FFLFRX]",False,"invalid command")],
            "pixelcanvas":[(BY_SLUG["pixelcanvas"]["sample"],True,"8x8 canvas"),("pix[00033000/00333300/00333300/11033110/21111112/22211222/00233000/0003300]",False,"short last row")],
        }
        return {slug:rows for slug,rows in cases.items() if slug in BY_SLUG}

    def new_experiment_edges(self):
        self.edges(self.new_edge_cases())

    def sudoku_boundaries(self):
        rec={};self.report["sudoku_boundaries"]=rec
        try:
            self.open(BY_SLUG["sudoku"],fresh=True)
            samples=[" 112233445 ","/112233445/",";112233445;"," 123456789 ","/123456789/"," 112233445", "112233445 "]
            rows=[]
            for text in samples:
                self.editor.fill(text)
                on=self.snapshot();self.toggle.uncheck();off=self.snapshot();self.toggle.check()
                rows.append({"text":text,"editor":compare_png(on,off)})
                safe=str(len(rows));(self.out/("sudoku-"+safe+"-on.png")).write_bytes(on)
                (self.out/("sudoku-"+safe+"-off.png")).write_bytes(off)
            rec["samples"]=rows
            # The same font in a non-editable span distinguishes a native
            # text control's shaping runs from general CSS text shaping.
            rec["span_widths"]=self.page.evaluate("""(samples)=>{
                const span=document.createElement('span');
                span.style.cssText='position:absolute;white-space:pre;visibility:hidden;font-family:"SmartOT-Sudoku";font-size:48px;';
                document.body.append(span);
                const result=samples.map(text=>{
                    span.textContent=text;span.style.fontFeatureSettings='"calt" 1';
                    const on=span.getBoundingClientRect().width;
                    span.style.fontFeatureSettings='"calt" 0';
                    return {text,on,off:span.getBoundingClientRect().width};
                });span.remove();return result;
            }""",samples)
        except Exception as exc:self.record_failure("sudoku-boundaries",exc,rec)

    def palettes(self):
        for slug in PALETTE_SLUGS:
            rec={"slug":slug};self.report["palettes"].append(rec)
            try:
                file,warning,original=self.open(BY_SLUG[slug]); rec["variant"]=file
                self.page.locator('[data-more="paletteBox"]').click()
                self.page.locator("#paletteBox").wait_for(state="visible")
                if not original:
                    assert_ok(self.page.locator("#downloadFont").is_disabled(),"empty CPAL has enabled download")
                    rec["status"]="no palette by design";continue
                if len(original)>24:
                    assert_ok(self.page.locator("#pickers input").count()==0,"oversize palette should not have pickers")
                    rec["status"]="large fixed palette by design";continue
                picker=self.page.locator("#pickers input").first
                before=self.snapshot()
                colour="#ff00aa" if original[0]!="#ff00aa" else "#00ccaa"
                picker.fill(colour)
                self.page.wait_for_function("(name)=>document.querySelector('#editor').style.fontFamily.includes(name+'-custom-')",arg=f'SmartOT-{BY_SLUG[slug]["name"]}')
                after=self.snapshot()
                rec["pixel_delta"]=compare_png(before,after)
                if not rec["pixel_delta"]["changed"] and slug!="animated-svg":
                    self.visual_flag(slug+"-palette","palette change loaded but sample had no visible recolouring",before,after)
                # A nonempty CPAL has a browser-facing download, verify the
                # actual payload and its filename, not a JS-selected string.
                with self.page.expect_download(timeout=12000) as event:
                    self.page.locator("#downloadFont").click()
                download=event.value
                assert_ok(download.suggested_filename==file+".ttf",
                          f"Download chose {download.suggested_filename}, expected {file}.ttf")
                downloaded_path=self.out/(slug+"-download.ttf"); download.save_as(downloaded_path)
                data=downloaded_path.read_bytes()
                actual=font_palette(data)
                assert_ok(actual[0]==colour,f"download CPAL first entry {actual[0]}, expected {colour}")
                src=(ROOT/"fonts-ttf"/(file+".ttf")).read_bytes()
                assert_ok(set(font_tables(data))==set(font_tables(src)),"download changed font table set")
                rec.update({"download":download.suggested_filename,"changed_rgb":actual[0],"status":"checked"})
                downloaded_path.unlink() # don't publish downloadable assets in artifacts
            except Exception as exc:self.record_failure(slug+"-palette",exc,rec)
            finally:
                # Close the more panel to avoid affecting the next specimen.
                if self.page.locator("#paletteBox").is_visible():
                    self.page.locator('[data-more="paletteBox"]').click()

    def independent_render_checks(self):
        rec={};self.report["independent_render_checks"]=rec
        try:
            self.open(BY_SLUG["data-plot"])
            with self.page.expect_download(timeout=12000) as event:
                self.page.locator("#dataPlotDownload a").click()
            download=event.value
            assert_ok(download.suggested_filename=="SmartOT-DataPlot.ttf","DataPlot downloaded wrong font")
            p=self.out/"data-plot-download.ttf";download.save_as(p)
            tags=font_tables(p.read_bytes());p.unlink()
            assert_ok(not {"fvar","gvar"} & tags.keys(),"DataPlot download still variable")
            rec["static_dataplot"]=True
            # Use real DOM layout from the loaded font to test contraction:
            # our test span is separate, never inserted into user text.
            widths=self.page.evaluate('''() => {
                const span=document.createElement("span");
                span.style.cssText='position:absolute;white-space:pre;visibility:hidden;font-family:"SmartOT-DataPlot";font-size:48px;';
                document.body.append(span);
                const result=[];
                for (const text of ["bars[20,55,80]","line[10,40,25]","ring[73]","bars[01]"]){
                    span.textContent=text; span.style.fontFeatureSettings='"calt" 1';
                    const on=span.getBoundingClientRect().width;
                    span.style.fontFeatureSettings='"calt" 0';
                    result.push({text,on,off:span.getBoundingClientRect().width});
                }
                span.remove();return result;
            }''')
            rec["chart_widths"]=widths
            for item in widths:
                if item["text"]=="bars[01]":
                    assert_ok(abs(item["on"]-item["off"])<0.5,"malformed chart altered width")
                else: assert_ok(item["on"]<item["off"],"valid chart didn't contract into font-native glyphs")
        except Exception as exc:self.record_failure("dataplot-render-download",exc,rec)

    def clipboard(self):
        rec={};self.report["clipboard"]=rec
        try:
            self.open(BY_SLUG["data-plot"]); raw="bars[20,55,80] ring[73]"
            self.editor.fill(raw)
            self.editor.select_text()
            selection=self.editor.evaluate("(e)=> e.value.slice(e.selectionStart,e.selectionEnd)")
            assert_ok(selection==raw,"raw selected text was not the typed chart expression")
            rec["raw_selection"]=selection
            # Chrome supports explicit clipboard permissions. Firefox and
            # WebKit may deny the OS clipboard in headless mode; report that
            # separately rather than pretending selection is a clipboard test.
            try:self.page.context.grant_permissions(["clipboard-read","clipboard-write"])
            except Exception:pass
            self.editor.press("Control+C")
            copied=self.page.evaluate("""async()=> {
                try { return await Promise.race([
                    navigator.clipboard.readText().then(text=>({text})),
                    new Promise(resolve=>setTimeout(()=>resolve({unavailable:"clipboard read timed out"}),2500))
                ]); }
                catch(e) { return {unavailable:String(e)}; }
            }""")
            rec["clipboard_read"]=copied
            if "text" in copied:
                assert_ok(copied["text"]==raw,"native clipboard did not return plain input")
                rec["status"]="native clipboard checked"
            else: rec["status"]="native clipboard unavailable; raw selection checked"
        except Exception as exc:self.record_failure("clipboard",exc,rec)

    def mobile_layout(self):
        rec={"viewport_label":"390×844 mobile viewport on desktop engine; not iOS"};self.report["mobile_layout"]=rec
        try:
            self.page.set_viewport_size({"width":390,"height":844})
            self.page.goto(self.url,wait_until="domcontentloaded")
            self.page.locator("#home .home-sample").first.wait_for()
            # Home contenteditable typing and filter rerender are a separate
            # entry point from the full-size textarea.
            sample=self.page.locator('.home-sample[data-slug="data-plot"]')
            sample.scroll_into_view_if_needed();sample.click()
            raw="bars[20,55,80]"
            sample.fill(raw)
            sample.press("End");sample.press("Space");sample.press("Backspace")
            assert_ok(sample.text_content()==raw,"home editor failed plain-text roundtrip")
            rec["home_contenteditable"]=True
            data_chip=self.page.locator("#homeGroupChips").get_by_role("button",name=BY_SLUG["data-plot"]["group"],exact=True)
            data_chip.click()
            assert_ok(self.page.locator('.home-sample[data-slug="data-plot"]').text_content()==raw,"home edit lost on filtering")
            self.page.locator("#homeGroupChips").get_by_role("button",name="All",exact=True).click()
            cases=[]
            for slug in MOBILE_SLUGS:
                self.open(BY_SLUG[slug])
                # Fixed toolbar must stay reachable and editor must fit.
                bounds=self.page.evaluate("""() => {
                    let rect=id=>{let r=document.querySelector(id).getBoundingClientRect();return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:r.width};};
                    return {width:innerWidth,scrollWidth:document.documentElement.scrollWidth,
                        editor:rect('#editor'),pager:rect('.pager'),navVisible:getComputedStyle(document.querySelector('nav')).display};
                }""")
                assert_ok(bounds["editor"]["left"]>=-1 and bounds["editor"]["right"]<=390+1,
                          f"{slug} editor horizontally clipped: {bounds}")
                assert_ok(bounds["pager"]["left"]>=-1 and bounds["pager"]["right"]<=390+1 and bounds["pager"]["width"]>0,
                          f"{slug} pager horizontally clipped: {bounds}")
                cases.append({"slug":slug,**bounds})
            rec["cases"]=cases
            self.page.locator("#pagerName").click()
            self.page.wait_for_function("()=>document.body.classList.contains('menu-open')")
            self.page.locator("#sheetClose").click()
            self.page.wait_for_function("()=>!document.body.classList.contains('menu-open')")
            rec["navigation_sheet"]=True
            self.page.locator("#themeBtn").click()
            self.wait_frame()
            assert_ok(self.page.evaluate("()=>['light','dark'].includes(document.documentElement.dataset.theme)"),"theme switch failed")
            rec["theme"]=self.page.evaluate("()=>document.documentElement.dataset.theme")
            self.page.screenshot(path=self.out/"mobile-viewport.png",animations="disabled")
            rec["status"]="checked"
        except Exception as exc:self.record_failure("mobile-layout",exc,rec)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--browser",choices=("chromium","firefox","webkit"),required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--all-live",action="store_true",help="compare whole-specimen native live typing against fresh text for every registered font")
    parser.add_argument("--home-edges",action="store_true",help="exercise independent Home card rendering contracts")
    parser.add_argument("--new-edges",action="store_true",help="exercise additional new experiment live input contracts")
    parser.add_argument("--smoke",action="store_true",help="skip exhaustive registry loop for local debugging")
    args=parser.parse_args()
    if args.all_live and args.smoke:parser.error("--all-live requires the full specimen loop")
    out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    report={"engine":args.browser,"coverage_label":"Linux WebKit surrogate, not Safari/iOS" if args.browser=="webkit" else "Playwright bundled desktop engine",
            "expected_specimens":len(REGISTRY),"specimens":[],"edges":[],"palettes":[],
            "failures":[],"visual_findings":[],"page_errors":[],"http_errors":[],"request_failures":[]}
    try:
        with serve() as url, sync_playwright() as pw:
            browser=getattr(pw,args.browser).launch(headless=True)
            report["version"]=browser.version
            context=browser.new_context(viewport={"width":1440,"height":900},accept_downloads=True,
                                        color_scheme="light",reduced_motion="reduce")
            page=context.new_page();page.set_default_timeout(12000)
            runner=BrowserQA(args.browser,page,out,report,url)
            runner.home()
            if not args.smoke:runner.all_specimens(all_live=args.all_live)
            runner.edges()
            if args.home_edges:runner.home_edges(extra=args.new_edges)
            if args.new_edges:runner.new_experiment_edges()
            runner.sudoku_boundaries();runner.palettes();runner.independent_render_checks();runner.clipboard();runner.mobile_layout()
            report["requested_font_assets"]=sorted(runner.local_requests)
            context.close();browser.close()
    except Exception as exc:
        report["failures"].append(f"suite: {type(exc).__name__}: {exc}")
        traceback.print_exc()
    finally:write_report(out,report)
    count=sum(x.get("status")=="checked" for x in report["specimens"])
    print(f"{args.browser}: {count}/{len(REGISTRY)} specimens checked, {len(report['failures'])} hard failures, {len(report['visual_findings'])} visual findings",flush=True)
    # Visual differences are observations (some fonts' colour may not paint
    # in an engine), not silent passes. Hard failures and page JS errors
    # are failures. Local HTTP errors are retained for diagnosis.
    return int(bool(report["failures"] or report["page_errors"] or report["visual_findings"]))


if __name__=="__main__":sys.exit(main())
