"""E3 của docs/18 mục 11.3: chạy PP-DocLayoutV3 trên ảnh scan giả, ghi vùng + loại + thứ tự đọc ra JSON.

Chạy trong một container TẠM từ image svt-ocr-engine:dev (có transformers 5.12.1, đã có pp_doclayout_v3), CHỈ CPU,
để không đụng server OCR đang chạy và VRAM của qwen3-4b:

    docker run --rm --cpus 4 -e OMP_NUM_THREADS=4 \
      -v D:/Project/AI/ocr-engine/models:/models:ro -v D:/Project/AI/ocr-engine:/work:ro \
      -v D:/Project/AI/data/eval:/eval svt-ocr-engine:dev \
      python /work/probe_layout.py --pages 1

Đầu ra: /eval/nd30-layout/<văn bản>/<mức>/p001.json  {"ms", "width", "height", "regions": [{order, label, score, box, polygon}]}
Chấm điểm ở phía backend: `python -m app.ocr.eval_layout`.
"""

import argparse
import json
import time
from pathlib import Path

import torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModelForObjectDetection

MODEL = "/models/pp-doclayout-v3"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", default="/eval/nd30-scan")
    ap.add_argument("--out", default="/eval/nd30-layout")
    ap.add_argument("--levels", default="sach,vua,xau")
    ap.add_argument("--pages", type=int, default=1)
    ap.add_argument("--threshold", type=float, default=0.3)
    ap.add_argument("--ext", default="jpg", help="đuôi ảnh: jpg (scan giả) hoặc png (ảnh đã khử nghiêng của E4)")
    args = ap.parse_args()

    torch.set_grad_enabled(False)
    t0 = time.perf_counter()
    model = AutoModelForObjectDetection.from_pretrained(MODEL).eval()
    proc = AutoImageProcessor.from_pretrained(MODEL)
    print(f"nạp model {time.perf_counter() - t0:.1f}s", flush=True)
    labels = model.config.id2label

    for doc in sorted(p for p in Path(args.scan).iterdir() if p.is_dir()):
        for lv in args.levels.split(","):
            for i in range(1, args.pages + 1):
                img_path = doc / lv / f"p{i:03d}.{args.ext}"
                if not img_path.exists():
                    continue
                image = Image.open(img_path).convert("RGB")
                t = time.perf_counter()
                inputs = proc(images=image, return_tensors="pt")
                outputs = model(**inputs)
                res = proc.post_process_object_detection(
                    outputs, threshold=args.threshold, target_sizes=[image.size[::-1]])[0]
                ms = (time.perf_counter() - t) * 1000
                regions = []
                for k, (score, lab, box, poly) in enumerate(
                        zip(res["scores"], res["labels"], res["boxes"], res["polygon_points"])):
                    regions.append({
                        "order": k,  # kết quả đã xếp theo thứ tự đọc (model card)
                        "label": labels[int(lab)],
                        "score": round(float(score), 3),
                        "box": [round(float(v), 1) for v in box.tolist()],
                        "polygon": [[round(float(x), 1), round(float(y), 1)] for x, y in
                                    (poly.tolist() if hasattr(poly, "tolist") else poly)],
                    })
                out = Path(args.out) / doc.name / lv
                out.mkdir(parents=True, exist_ok=True)
                (out / f"p{i:03d}.json").write_text(json.dumps(
                    {"ms": round(ms), "width": image.width, "height": image.height, "regions": regions},
                    ensure_ascii=False), "utf-8")
                print(f"{doc.name} {lv} p{i}: {len(regions)} vùng, {ms:.0f} ms", flush=True)


if __name__ == "__main__":
    main()
