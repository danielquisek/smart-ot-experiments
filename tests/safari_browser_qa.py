#!/usr/bin/env python3
"""Native SafariDriver smoke tests on a disposable macOS runner.

--platform desktop is actual preinstalled macOS Safari; --platform
ios-simulator boots an available iPhone simulator (not a physical iPhone).
A startup/setup failure is reported as unavailable, not a passed test.
"""
import argparse
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
import traceback

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.safari.options import Options
from selenium.webdriver.safari.service import Service
from selenium.webdriver.support.ui import WebDriverWait

from browser_qa_common import (BY_SLUG, CAPS_JS, EDGE_CASES, PALETTE_SLUGS,
    ROOT, serve, expected_variant, font_palette, compare_png, assert_ok, write_report)


def run_command(args, timeout=30):
    result=subprocess.run(args,capture_output=True,text=True,timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"{' '.join(args)} exited {result.returncode}: {result.stderr or result.stdout}")
    return result.stdout.strip()


def boot_simulator():
    info=json.loads(run_command(["xcrun","simctl","list","devices","available","--json"],timeout=180))
    available=[]
    for runtime,devices in info.get("devices",{}).items():
        if ".iOS-" not in runtime:continue
        version=tuple(int(x) for x in re.findall(r"\d+",runtime.split(".iOS-")[-1]))
        for device in devices:
            if "iPhone" in device.get("name","") and device.get("isAvailable"):
                available.append((version,device.get("state")=="Booted",device))
    if not available:
        raise RuntimeError("No available iPhone iOS Simulator devices on this runner")
    version,booted,device=sorted(available,key=lambda a:(a[0],a[1]),reverse=True)[0]
    udid=device["udid"]
    if not booted:run_command(["xcrun","simctl","boot",udid],timeout=90)
    run_command(["xcrun","simctl","bootstatus",udid,"-b"],timeout=300)
    return {"udid":udid,"name":device["name"],"runtime":".".join(map(str,version))}


class SafariQA:
    def __init__(self, driver, base, out, report):
        self.driver=driver;self.wait=WebDriverWait(driver,15)
        self.base=base;self.out=out;self.report=report
        driver.get(base)
        self.wait.until(lambda d:d.find_elements(By.CSS_SELECTOR,"#home .home-sample"))
        self.caps=driver.execute_script("return ("+CAPS_JS+")()")
        report["capabilities"]=self.caps
        report["home_count"]=len(driver.find_elements(By.CSS_SELECTOR,"#home .home-sample"))

    def element(self, elem_id):
        return self.driver.find_element(By.ID,elem_id)

    def toggle(self, on):
        e=self.element("calt")
        if e.is_selected()!=on:e.click()
        self.wait.until(lambda d:self.element("calt").is_selected()==on)

    def open(self, slug):
        e=BY_SLUG[slug];name=e["name"];driver=self.driver
        url=self.base+"#"+slug
        if driver.current_url!=url:driver.get(url)
        self.wait.until(lambda d:self.element("expName").text==name)
        self.toggle(True)
        family="SmartOT-"+name
        faces=driver.execute_async_script('''
            const family=arguments[0], text=arguments[1], done=arguments[arguments.length-1];
            document.fonts.load('32px "'+family+'"',text)
                .then(f=>done(f.map(x=>({family:x.family,status:x.status}))))
                .catch(e=>done({error:String(e)}));
        ''',family,e["sample"])
        assert_ok(isinstance(faces,list) and faces and all(f["status"]=="loaded" for f in faces),
                  f"FontFace did not load: {faces!r}")
        file,warning=expected_variant(name,self.caps)
        css=driver.execute_script('''
            return Array.from(document.styleSheets).flatMap(s=>{
                try{return Array.from(s.cssRules);}catch{return [];}
            }).filter(r=>r.style && (r.style.getPropertyValue("font-family")||"").includes(arguments[0]))
            .map(r=>r.cssText).filter(t=>t.includes("@font-face"));
        ''',family)
        assert_ok(any("fonts/"+file+".woff2" in line for line in css),f"Wrong font variant: {css!r}")
        badge=self.element("expBrowserWarning")
        actual=badge.text if badge.is_displayed() else ""
        assert_ok(actual==warning,f"Badge {actual!r}, expected {warning!r}")
        self.wait.until(lambda d:self.element("paletteNote").get_attribute("textContent")!="Loading palette…")
        return file,warning

    def snapshot(self):
        e=self.element("editor")
        overlay=self.driver.find_element(By.CSS_SELECTOR,".editor-wrap .switch")
        visibility=self.driver.execute_script("const e=arguments[0],v=e.style.visibility;e.style.visibility='hidden';return v;",overlay)
        try:
            self.driver.execute_script("arguments[0].blur();arguments[0].scrollTop=0;arguments[0].scrollLeft=0;",e)
            # SafariDriver screenshots do not disable the focus transition.
            self.driver.execute_async_script("const done=arguments[arguments.length-1];setTimeout(()=>requestAnimationFrame(()=>requestAnimationFrame(done)),200);")
            return e.screenshot_as_png
        finally:
            self.driver.execute_script("arguments[0].style.visibility=arguments[1];",overlay,visibility)

    def fresh_batch_text(self,slug,text):
        # Native typing is exercised independently. Set value once in a
        # freshly loaded app as a diagnostic reference for full-run shaping.
        self.driver.refresh()
        self.open(slug)
        e=self.element("editor")
        self.driver.execute_script("arguments[0].value=arguments[1];arguments[0].dispatchEvent(new Event('input',{bubbles:true}));",e,text)
        assert_ok(e.get_property("value")==text,"batch reference text mismatch")
        return e

    def input_text(self,text):
        e=self.element("editor");e.clear();e.send_keys(text)
        assert_ok(e.get_property("value")==text,"native keyboard text mismatch")
        return e

    def roundtrip(self,text):
        e=self.element("editor")
        self.driver.execute_script("arguments[0].focus();arguments[0].setSelectionRange(arguments[0].value.length,arguments[0].value.length);",e)
        e.send_keys(" ");assert_ok(e.get_property("value")==text+" ","native space did not append")
        e.send_keys(Keys.BACKSPACE);assert_ok(e.get_property("value")==text,"native backspace did not restore raw text")

    def fail(self,name,exc):
        self.report["failures"].append(f"{name}: {type(exc).__name__}: {exc}")
        print("FAIL",name,exc,flush=True)
        try:self.driver.save_screenshot(str(self.out/(re.sub(r"[^a-zA-Z0-9_-]+","-",name)+".png")))
        except Exception:pass

    def visual_flag(self,name,msg,before=None,after=None):
        self.report["visual_findings"].append({"test":name,"finding":msg})
        print("VISUAL FINDING",name,msg,flush=True)
        safe=re.sub(r"[^a-zA-Z0-9_-]+","-",name)
        if before is not None:(self.out/(safe+"-before.png")).write_bytes(before)
        if after is not None:(self.out/(safe+"-after.png")).write_bytes(after)

    def smoke(self):
        for slug in ("animated-svg","gradients","variable-colr","data-plot","rounder","expiry","wordle"):
            rec={"slug":slug};self.report["specimens"].append(rec)
            try:
                file,warning=self.open(slug);rec.update({"variant":file,"badge":warning})
                text=BY_SLUG[slug]["sample"];self.input_text(text)
                a=self.snapshot();self.toggle(False);b=self.snapshot()
                rec["calt_delta"]=compare_png(a,b)
                if not rec["calt_delta"]["changed"] and slug!="variable-colr":
                    self.visual_flag(slug,"no visible calt-on/off difference",a,b)
                self.toggle(True);self.roundtrip(text)
                rec["raw_text_roundtrip"]=True
                if slug=="data-plot":
                    assert_ok(not self.driver.find_elements(By.CSS_SELECTOR,"#plotWidth,#plotWeight"),"DataPlot axis controls unexpectedly present")
                    assert_ok(self.element("dataPlotDownload").is_displayed(),"static download link hidden")
                rec["status"]="checked"
            except Exception as exc:self.fail(slug,exc)
        # Reproduce the most important boundary cases independently with
        # native typing, not relying on a headless Linux render.
        for slug in ("rounder","expiry","wordle","data-plot"):
            # First valid and first malformed/no-effect case.
            cases=EDGE_CASES[slug];chosen=[cases[0],next(c for c in cases if not c[1])]
            for i,(text,expected,label) in enumerate(chosen):
                rec={"slug":slug,"text":text,"case":label,"expect_difference":expected}
                self.report["edges"].append(rec)
                try:
                    self.open(slug);self.input_text(text)
                    a=self.snapshot();self.toggle(False);b=self.snapshot()
                    rec["delta"]=compare_png(a,b)
                    self.toggle(True);restored=self.snapshot()
                    rec["toggle_restore_delta"]=compare_png(a,restored)
                    self.fresh_batch_text(slug,text)
                    fresh_on=self.snapshot();self.toggle(False);fresh_off=self.snapshot()
                    rec["fresh_delta"]=compare_png(fresh_on,fresh_off)
                    rec["live_vs_fresh_on"]=compare_png(a,fresh_on)
                    rec["live_vs_fresh_off"]=compare_png(b,fresh_off)
                    for suffix,delta,want,before,after in (
                        ("live",rec["delta"],expected,a,b),
                        ("fresh",rec["fresh_delta"],expected,fresh_on,fresh_off),
                        ("typing",rec["live_vs_fresh_on"],False,a,fresh_on),
                        ("literal",rec["live_vs_fresh_off"],False,b,fresh_off),
                        ("toggle",rec["toggle_restore_delta"],False,a,restored)):
                        if delta["changed"]!=want:
                            self.visual_flag(f"{slug}-edge-{i}-{suffix}",f"{label}: {suffix} expected visual difference {want}",before,after)
                    self.toggle(True);self.roundtrip(text);rec["status"]="checked"
                except Exception as exc:self.fail(f"{slug}-edge-{i}",exc)
        # Same compatible TTF/palette path; Selenium Safari does not expose
        # an automated file-download payload API, so inspect the actual
        # recoloured bytes before download and say so explicitly.
        for slug in PALETTE_SLUGS:
            rec={"slug":slug};self.report["palettes"].append(rec)
            try:
                file,warning=self.open(slug);rec["variant"]=file
                colours=font_palette((ROOT/"fonts-ttf"/(file+".ttf")).read_bytes())
                button=self.driver.find_element(By.CSS_SELECTOR,'[data-more="paletteBox"]')
                if not self.element("paletteBox").is_displayed():button.click()
                if not colours or len(colours)>24:
                    rec["status"]="no editable palette by design";continue
                picker=self.driver.find_element(By.CSS_SELECTOR,"#pickers input")
                colour="#ff00aa" if colours[0]!="#ff00aa" else "#00ccaa"
                self.driver.execute_script("arguments[0].value=arguments[1];arguments[0].dispatchEvent(new Event('input',{bubbles:true}));",picker,colour)
                self.wait.until(lambda d:"-custom-" in self.element("editor").value_of_css_property("font-family"))
                actual=self.driver.execute_script('''
                    const data=new DataView(recolouredBytes());
                    const cpal=tableOffset(data,"CPAL");
                    const p=cpal.offset+data.getUint32(cpal.offset+8)+4*data.getUint16(cpal.offset+12);
                    return {file:paletteState.file, rgb:"#"+hex2(data.getUint8(p+2))+hex2(data.getUint8(p+1))+hex2(data.getUint8(p))};
                ''')
                assert_ok(actual["file"]==file and actual["rgb"]==colour,
                          f"Wrong fallback or palette bytes: {actual!r}")
                assert_ok(self.element("downloadFont").is_enabled(),"download button disabled after palette edit")
                rec.update({"status":"recolour and output bytes checked; file download not automated by SafariDriver","rgb":actual["rgb"]})
            except Exception as exc:self.fail(slug+"-palette",exc)
            finally:
                try:
                    if self.element("paletteBox").is_displayed():self.driver.find_element(By.CSS_SELECTOR,'[data-more="paletteBox"]').click()
                except Exception:pass


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--platform",choices=("desktop","ios-simulator"),required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    report={"platform":args.platform,"host":platform.platform(),"coverage_label":"Native macOS Safari" if args.platform=="desktop" else "Native Safari on an iOS Simulator, not a physical iPhone",
            "status":"starting","setup":{},"specimens":[],"edges":[],"palettes":[],"failures":[],"visual_findings":[]}
    driver=None
    try:
        # Official SafariDriver activation on disposable host; no stored
        # credentials, and no existing user's Safari profile is used.
        run_command(["sudo","-n","/usr/bin/safaridriver","--enable"],timeout=35)
        report["setup"]["safaridriver_enabled"]=True
        options=Options()
        if args.platform=="ios-simulator":
            simulator=boot_simulator();report["setup"]["simulator"]=simulator
            options.set_capability("platformName","ios")
            options.set_capability("safari:useSimulator",True)
            options.set_capability("safari:deviceUDID",simulator["udid"])
        with serve() as url:
            driver=webdriver.Safari(service=Service(executable_path="/usr/bin/safaridriver"),options=options)
            driver.set_page_load_timeout(25);driver.set_script_timeout(20)
            report["webdriver_capabilities"]=driver.capabilities
            if args.platform=="desktop":
                try:driver.set_window_size(1280,850)
                except Exception:pass
            report["status"]="running"
            qa=SafariQA(driver,url,out,report);qa.smoke()
            report["status"]="checked"
    except Exception as exc:
        report["status"]="unavailable" if report["status"]=="starting" else "failed"
        report["failures"].append(f"{type(exc).__name__}: {exc}")
        traceback.print_exc()
    finally:
        if driver is not None:
            try:driver.quit()
            except Exception:pass
        write_report(out,report)
    print(f"{report['coverage_label']}: {report['status']}; {len(report['failures'])} failures; {len(report['visual_findings'])} visual findings",flush=True)
    return int(bool(report["failures"] or report["visual_findings"]))


if __name__=="__main__":sys.exit(main())
