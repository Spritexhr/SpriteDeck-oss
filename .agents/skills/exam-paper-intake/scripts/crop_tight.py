import os
import sys
import argparse
from PIL import Image

# 强制统一标准 UTF-8 控制台输出
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def get_tight_bbox(img, box_coords, pad_x=10, pad_y=8, dark_threshold=220):
    """
    基于 PIL 的自适应紧凑切图算法 (Tight BBox)
    在粗选框范围内扫描暗像素边界，去除上下无关留白或相邻题目干扰
    """
    w, h = img.size
    left, top, right, bottom = box_coords
    left = max(0, min(w, int(left)))
    top = max(0, min(h, int(top)))
    right = max(0, min(w, int(right)))
    bottom = max(0, min(h, int(bottom)))

    if right <= left or bottom <= top:
        return (left, top, right, bottom)

    cropped = img.crop((left, top, right, bottom))
    gray = cropped.convert("L")
    cw, ch = gray.size
    pix = gray.load()

    min_x, max_x = cw, 0
    min_y, max_y = ch, 0
    found_dark = False

    for y in range(ch):
        for x in range(cw):
            if pix[x, y] < dark_threshold:
                found_dark = True
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y

    if not found_dark or min_x > max_x or min_y > max_y:
        return (left, top, right, bottom)

    tight_left = max(0, left + min_x - pad_x)
    tight_top = max(0, top + min_y - pad_y)
    tight_right = min(w, left + max_x + pad_x)
    tight_bottom = min(h, top + max_y + pad_y)

    return (tight_left, tight_top, tight_right, tight_bottom)


def crop_image(input_path, output_path, box_coords, is_normalized=True, pad_x=10, pad_y=8):
    """
    裁剪单张图片并保存
    :param input_path: 输入图片绝对路径
    :param output_path: 输出图片绝对路径
    :param box_coords: 4个数字的列表 (ymin xmin ymax xmax) 或 (left top right bottom)
    :param is_normalized: 是否为 0~1000 归一化坐标
    """
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"未找到原始图片: {input_path}")

    with Image.open(input_path) as img:
        w, h = img.size
        vals = [float(v) for v in box_coords]
        if is_normalized or all(0.0 <= v <= 1000.0 for v in vals):
            ymin, xmin, ymax, xmax = vals
            left = max(0, int(xmin * w / 1000.0))
            top = max(0, int(ymin * h / 1000.0))
            right = min(w, int(xmax * w / 1000.0))
            bottom = min(h, int(ymax * h / 1000.0))
            raw_box = (left, top, right, bottom)
        else:
            raw_box = (int(vals[0]), int(vals[1]), int(vals[2]), int(vals[3]))

        tight_box = get_tight_bbox(img, raw_box, pad_x=pad_x, pad_y=pad_y)
        cropped = img.crop(tight_box)
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        cropped.save(output_path, quality=95)
        return tight_box, output_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="自适应紧凑切图工具 (Tight BBox)")
    parser.add_argument("--input", "-i", required=True, help="原始试卷图片路径")
    parser.add_argument("--output", "-o", required=True, help="输出切片图片路径")
    parser.add_argument(
        "--box",
        "-b",
        nargs=4,
        type=float,
        required=True,
        help="裁剪坐标 ymin xmin ymax xmax (0~1000 归一化) 或 left top right bottom",
    )
    parser.add_argument("--pad-x", type=int, default=10, help="左右边距填充 (默认 10px)")
    parser.add_argument("--pad-y", type=int, default=8, help="上下边距填充 (默认 8px)")

    args = parser.parse_args()
    tight_box, out_file = crop_image(
        args.input, args.output, args.box, pad_x=args.pad_x, pad_y=args.pad_y
    )
    print(f"✅ 切图完成: {out_file} (最终像素外接框: {tight_box})")
