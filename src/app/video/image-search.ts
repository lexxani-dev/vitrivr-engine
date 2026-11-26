export interface SearchImage {dataUrl: string; base64: string; descriptor: number[]; name: string;}

export async function readSearchImage(file: File): Promise<SearchImage> {
  if (!['image/jpeg', 'image/png'].includes(file.type)) throw new Error('Choose a JPG or PNG image.');
  if (file.size === 0 || file.size > 10 * 1024 * 1024) throw new Error('Choose an image smaller than 10 MB.');
  const dataUrl = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error('The image could not be read. Please choose it again.'));
    reader.onload = () => resolve(String(reader.result));
    reader.readAsDataURL(file);
  });
  const image = new Image();
  image.src = dataUrl;
  try { await image.decode(); } catch { throw new Error('This file is not a readable JPG or PNG image.'); }
  const canvas = document.createElement('canvas');
  canvas.width = 8; canvas.height = 8;
  const context = canvas.getContext('2d');
  if (!context) throw new Error('Image search needs a browser with canvas support.');
  context.fillStyle = '#fff'; context.fillRect(0, 0, 8, 8);
  context.drawImage(image, 0, 0, 8, 8);
  const pixels = context.getImageData(0, 0, 8, 8).data;
  return {dataUrl, base64: dataUrl.slice(dataUrl.indexOf(',') + 1), name: file.name || 'Pasted screenshot',
    descriptor: Array.from(pixels).filter((_, i) => i % 4 !== 3)};
}

export function imageSimilarity(a: number[], b: number[]): number {
  if (!a.length || a.length !== b.length) return 0;
  return Math.max(0, 1 - Math.sqrt(a.reduce((sum, value, i) => sum + ((value - b[i]) / 255) ** 2, 0) / a.length));
}
