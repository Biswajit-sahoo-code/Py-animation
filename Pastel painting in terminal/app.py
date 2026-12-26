# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""Interactive studio:  python app.py  then open the printed local address."""
import os, tempfile
import cv2
import gradio as gr
from render import render

def paint(photo, style, intensity, speed):
    if not photo:
        raise gr.Error("Upload a photo first.")
    out = os.path.join(tempfile.mkdtemp(), "portrait.mp4")
    try:
        for frac, frame in render(photo, out, style.lower().replace(" ", "_"), intensity, speed):
            if frame is not None and frac < 1:
                yield cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), None, None, f"Painting… {int(frac * 100)}%"
    except (Exception, SystemExit) as e:
        raise gr.Error(str(e))
    png = out.replace(".mp4", "_painting.png")
    yield cv2.cvtColor(cv2.imread(png), cv2.COLOR_BGR2RGB), out, png, "Done. Download below."

with gr.Blocks(title="Pastel Portrait Studio") as demo:
    gr.Markdown("# Pastel Portrait Studio\nUse a clear, front-facing photo you have permission to use.")
    with gr.Row():
        with gr.Column():
            photo = gr.Image(type="filepath", label="Your photograph")
            style = gr.Radio(["Oil pastel", "Impressionist", "Acrylic"], value="Oil pastel", label="Style")
            intensity = gr.Slider(.6, 1.6, 1.0, step=.1, label="Brushstroke intensity")
            speed = gr.Slider(.7, 2.0, 1.0, step=.1, label="Painting speed")
            go = gr.Button("Create yours ✨", variant="primary")
        with gr.Column():
            preview = gr.Image(label="Live preview")
            status = gr.Markdown()
            video = gr.Video(label="Drawing animation")
            art = gr.File(label="Finished painting (PNG)")
    go.click(paint, [photo, style, intensity, speed], [preview, video, art, status])

if __name__ == "__main__":
    demo.queue().launch()
