"""Screenshot comparison and visual diff logic."""

import io
import logging
import numpy as np
from PIL import Image as PILImage

logger = logging.getLogger("claude-vision-mcp.compare")


def compare_images(
    image_path_1: str,
    image_path_2: str,
    max_size: int = 800
) -> tuple:
    """
    Compare two screenshots and produce a diff visualization.

    Returns:
        Tuple of (diff_image_png_bytes, text_description).
    """
    img1 = PILImage.open(image_path_1).convert('RGB')
    img2 = PILImage.open(image_path_2).convert('RGB')

    if img1.size != img2.size:
        img2 = img2.resize(img1.size, PILImage.Resampling.LANCZOS)

    arr1 = np.array(img1, dtype=np.float32)
    arr2 = np.array(img2, dtype=np.float32)

    diff = np.abs(arr1 - arr2)

    total_pixels = diff.shape[0] * diff.shape[1]
    threshold = 20
    changed_mask = np.any(diff > threshold, axis=2)
    changed_pixels = int(np.sum(changed_mask))
    change_percentage = (changed_pixels / total_pixels) * 100

    description = f"Comparison of two images ({img1.size[0]}x{img1.size[1]}):\n"
    description += f"  Changed pixels: {changed_pixels:,} / {total_pixels:,} ({change_percentage:.1f}%)\n"

    if changed_pixels > 0:
        rmin, rmax = np.where(np.any(changed_mask, axis=1))[0][[0, -1]]
        cmin, cmax = np.where(np.any(changed_mask, axis=0))[0][[0, -1]]
        description += f"  Change region: ({cmin}, {rmin}) to ({cmax}, {rmax})\n"

        diff_normalized = np.clip(diff.max(axis=2) * 3, 0, 255).astype(np.uint8)
        diff_visual = np.zeros_like(arr1, dtype=np.uint8)
        diff_visual[:, :, 0] = diff_normalized

        blended = (arr1 * 0.4).astype(np.uint8)
        mask_3d = np.stack([changed_mask] * 3, axis=2)
        blended = np.where(
            mask_3d,
            np.clip(blended.astype(np.float32) + diff_visual.astype(np.float32), 0, 255).astype(np.uint8),
            blended
        )

        diff_img = PILImage.fromarray(blended)
    else:
        description += "  No significant differences detected.\n"
        dimmed = (arr1 * 0.5).astype(np.uint8)
        diff_img = PILImage.fromarray(dimmed)

    if max(diff_img.size) > max_size:
        diff_img.thumbnail((max_size, max_size), PILImage.Resampling.LANCZOS)

    buf = io.BytesIO()
    diff_img.save(buf, format='PNG', optimize=True)

    return buf.getvalue(), description
