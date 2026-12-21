# -*- coding: utf-8 -*-
"""
图像缝合与切片裁切拼接服务模块 (image_stitcher)
用于将跨页截断的考卷原题扫描图片进行上下纵向缝合与补全
"""
import os
from pathlib import Path
from PIL import Image


def stitch_images_vertically(top_path, bottom_path, output_path, gap=15):
    """
    垂直缝合两张图像 (top_path 在上, bottom_path 在下)
    :param top_path: 上半部分图像绝对路径或相对路径
    :param bottom_path: 下半部分图像绝对路径或相对路径
    :param output_path: 输出图像路径
    :param gap: 上下切片间的白色缝隙高度 (默认 15 像素)
    :return: output_path
    """
    img_top = Image.open(top_path).convert("RGB")
    img_bottom = Image.open(bottom_path).convert("RGB")

    max_w = max(img_top.width, img_bottom.width)
    total_h = img_top.height + img_bottom.height + gap

    # 创建白色背景画布
    merged = Image.new("RGB", (max_w, total_h), (255, 255, 255))
    merged.paste(img_top, (0, 0))
    merged.paste(img_bottom, (0, img_top.height + gap))

    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    merged.save(out_file, format="PNG")
    return str(out_file)


def crop_and_stitch(base_image_path, source_page_path, crop_box, position="below", gap=15, output_path=None):
    """
    从整页扫描图中裁切指定区域，并与已有切片图缝合
    :param base_image_path: 已有的题干切片图路径
    :param source_page_path: 来源原卷整页图路径 (如 page_055.jpeg)
    :param crop_box: 裁切区域元组 (left, top, right, bottom)
    :param position: 缝合位置 ('below' 表示裁切片段放在下方, 'above' 表示放在上方)
    :param gap: 缝合间隔 (默认 15 像素)
    :param output_path: 输出路径
    :return: output_path
    """
    base_img = Image.open(base_image_path).convert("RGB")
    page_img = Image.open(source_page_path)
    cropped_img = page_img.crop(crop_box).convert("RGB")

    max_w = max(base_img.width, cropped_img.width)
    total_h = base_img.height + cropped_img.height + gap

    merged = Image.new("RGB", (max_w, total_h), (255, 255, 255))

    if position == "below":
        merged.paste(base_img, (0, 0))
        merged.paste(cropped_img, (0, base_img.height + gap))
    else:  # above
        merged.paste(cropped_img, (0, 0))
        merged.paste(base_img, (0, cropped_img.height + gap))

    out_file = Path(output_path or base_image_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    merged.save(out_file, format="PNG")
    return str(out_file)
