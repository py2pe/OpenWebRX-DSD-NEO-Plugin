"""Optional headless Chromium layout check (requires playwright + Chromium).
Synthetic DOM reflecting the OpenWebRX+ mode grid; not a live receiver.
"""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright

css = (Path(__file__).resolve().parents[1]/"plugin/dsdneo-compact.css").read_text()
modes = ["FM","WFM","AM","LSB","USB","CW","SAM","BCFM","IQ","DMR","DMR NEO",
         "D-Star","D-STAR NEO","NXDN","NXDN NEO 48","NXDN NEO 96","YSF","YSF NEO",
         "P25","P25 NEO P1","P25 NEO P2","TETRA","TETRA NEO","TETRA DMO","DAB","HDR","DRM","M17","RADEL","RADEU"]
base = """
* {box-sizing:content-box}
body {font:16px sans-serif}
.openwebrx-section {display:block;overflow-y:hidden;max-height:15rem}
.openwebrx-section.closed {max-height:0}
.openwebrx-modes-grid {display:flex;flex-wrap:wrap;gap:5px}
.openwebrx-button {padding:4.2px;background:#373737;border-radius:5px;color:white;font-weight:bold}
.openwebrx-demodulator-button {text-align:center;font-size:12pt;height:19px}
.openwebrx-modes-grid .openwebrx-demodulator-button {flex:1 0 38px;white-space:nowrap}
"""
buttons = "".join(f'<div class="openwebrx-button openwebrx-demodulator-button">{m}</div>' for m in modes)
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/usr/bin/chromium"), args=["--no-sandbox"])
    for width,height in ((280,900),(240,640),(190,480)):
        page = browser.new_page(viewport={"width":width+24,"height":height})
        page.set_content(f'<style>{base}</style><div style="width:{width}px"><div id="openwebrx-section-modes">Modes</div><div class="openwebrx-section"><div class="openwebrx-modes"><div class="openwebrx-modes-grid">{buttons}</div><div>DIG</div></div></div><div id="control">Controls</div></div>')
        section = page.locator(".openwebrx-section")
        b = page.get_by_text("TETRA NEO",exact=True)
        page.add_style_tag(content=css)
        assert b.evaluate("e=>getComputedStyle(e).fontSize")=="12px"
        for label in modes:
            button=page.get_by_text(label,exact=True)
            button.scroll_into_view_if_needed()
            assert button.evaluate("e=>{const r=e.getBoundingClientRect(),s=e.closest('.openwebrx-section').getBoundingClientRect();return r.top>=s.top-1&&r.bottom<=s.bottom+1&&r.left>=s.left-1&&r.right<=s.right+1}")
        assert page.locator("#control").bounding_box()["y"] >= section.bounding_box()["y"]+section.bounding_box()["height"]-1
        section.evaluate("e=>e.classList.add('closed')")
        assert section.evaluate("e=>e.clientHeight")==0
        print(f"{width}px / viewport {height}px: all {len(modes)} buttons reachable; collapse and Controls OK")
        page.close()
    browser.close()
