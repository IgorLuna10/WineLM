/**
 * Client-side label photo preparation (F05, §7 & §11.2).
 *
 * Re-encoding through an HTML5 <canvas> downscales to the target edge (1024px full / 256px thumb)
 * and strips ALL EXIF metadata (including GPS coordinates) before upload.
 */

export interface PreparedPhoto {
  blob: Blob;
  width: number;
  height: number;
  bytes: number;
  contentType: 'image/jpeg';
}

async function reencodeImage(blob: Blob, maxEdge: number, quality = 0.72): Promise<PreparedPhoto> {
  const url = URL.createObjectURL(blob);
  try {
    const img = await new Promise<HTMLImageElement>((resolve, reject) => {
      const el = new Image();
      el.onload = () => resolve(el);
      el.onerror = () => reject(new Error('Could not decode image'));
      el.src = url;
    });

    const scale = Math.min(1, maxEdge / Math.max(img.width, img.height, 1));
    const width = Math.max(1, Math.round(img.width * scale));
    const height = Math.max(1, Math.round(img.height * scale));

    const canvas = document.createElement('canvas');
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext('2d');
    if (!ctx) throw new Error('Canvas 2D unavailable');
    ctx.drawImage(img, 0, 0, width, height);

    const outBlob = await new Promise<Blob>((resolve, reject) => {
      canvas.toBlob(
        (b) => (b ? resolve(b) : reject(new Error('Canvas encoding failed'))),
        'image/jpeg',
        quality
      );
    });

    return {
      blob: outBlob,
      width,
      height,
      bytes: outBlob.size,
      contentType: 'image/jpeg',
    };
  } finally {
    URL.revokeObjectURL(url);
  }
}

export async function prepareLabelPhotos(
  rawBlob: Blob
): Promise<{ thumb: PreparedPhoto; full: PreparedPhoto }> {
  const [thumb, full] = await Promise.all([
    reencodeImage(rawBlob, 256, 0.72),
    reencodeImage(rawBlob, 1024, 0.72),
  ]);
  return { thumb, full };
}
