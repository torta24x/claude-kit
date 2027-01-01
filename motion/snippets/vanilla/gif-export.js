// Export a canvas animation to GIF in the browser (Dev Desk handoff, reports). gifenc@1.0.3.
// Vendor: curl -o vendor/gifenc.esm.js https://cdn.jsdelivr.net/npm/gifenc@1.0.3/dist/gifenc.esm.js
// Artifact page: import from https://cdn.jsdelivr.net/npm/gifenc@1.0.3/+esm
import { GIFEncoder, quantize, applyPalette } from './vendor/gifenc.esm.js';

// drawFrame(ctx, i) paints frame i on the canvas. Returns a Blob (image/gif).
export function canvasToGif(canvas, frames, drawFrame, delayMs = 50) {
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  const gif = GIFEncoder();
  for (let i = 0; i < frames; i++) {
    drawFrame(ctx, i);
    const { data } = ctx.getImageData(0, 0, canvas.width, canvas.height);
    const palette = quantize(data, 256);
    gif.writeFrame(applyPalette(data, palette), canvas.width, canvas.height, { palette, delay: delayMs });
  }
  gif.finish();
  return new Blob([gif.bytes()], { type: 'image/gif' });
}
