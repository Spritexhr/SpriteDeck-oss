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


def process_image(input_path, output_path=None, rotation=0, crop_box=None):
    """
    对错题图片进行方向旋转与精准切图 (Crop)
    :param input_path: 输入图片路径
    :param output_path: 输出图片路径 (默认生成 _cropped.jpg)
    :param rotation: 旋转角度 (90, 180, 270)
    :param crop_box: 切图范围 [left, top, right, bottom] (像素绝对值) 或比例 [left_ratio, top_ratio, right_ratio, bottom_ratio] (0.0~1.0)
    :return: 处理后的图片保存路径
    """
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"未找到输入图片: {input_path}")

    img = Image.open(input_path)

    # 1. 旋转方向校正 (90 为顺时针或逆时针，统一用 PIL rotate)
    if rotation in [90, 180, 270]:
        img = img.rotate(rotation, expand=True)

    # 2. 边界裁剪
    if crop_box and len(crop_box) == 4:
        w, h = img.size
        # 若是 0~1 之间的浮点比例
        if all(0.0 <= float(v) <= 1.0 for v in crop_box):
            l = int(crop_box[0] * w)
            t = int(crop_box[1] * h)
            r = int(crop_box[2] * w)
            b = int(crop_box[3] * h)
            box = (l, t, r, b)
        else:
            box = tuple(map(int, crop_box))

        img = img.crop(box)

    if not output_path:
        base, ext = os.path.splitext(input_path)
        output_path = f"{base}_processed{ext or '.jpg'}"

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    img.save(output_path, quality=95)
    return output_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="错题图片切图与方向校正工具")
    parser.add_argument("--input", "-i", required=True, help="原图路径")
    parser.add_argument("--output", "-o", help="输出图片路径")
    parser.add_argument("--rotation", "-r", type=int, default=0, help="旋转角度 (90, 180, 270)")
    parser.add_argument("--crop", "-c", nargs=4, type=float, help="裁剪区域 left top right bottom")

    args = parser.parse_args()
    out = process_image(args.input, args.output, args.rotation, args.crop)
    print(f"PROCESSED_IMAGE: {out}")
