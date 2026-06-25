from pathlib import Path

from PIL import Image, UnidentifiedImageError


def _to_rgb(image):
    if image.mode in ("RGBA", "LA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        background.alpha_composite(rgba)
        return background.convert("RGB")
    return image.convert("RGB")


def convert_images_to_pdf(image_paths, output_pdf_path):
    if not image_paths:
        raise ValueError("请先选择要转换的图片。")

    pages = []
    try:
        for image_path in image_paths:
            path = Path(image_path)
            if not path.exists():
                raise ValueError(f"图片文件不存在：{path.name}")
            try:
                with Image.open(path) as image:
                    pages.append(_to_rgb(image))
            except UnidentifiedImageError as exc:
                raise ValueError(f"无法读取图片文件：{path.name}") from exc

        output_path = Path(output_pdf_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        first_page, remaining_pages = pages[0], pages[1:]
        first_page.save(output_path, "PDF", save_all=True, append_images=remaining_pages)
        return output_path
    except Exception:
        raise
    finally:
        for page in pages:
            page.close()
