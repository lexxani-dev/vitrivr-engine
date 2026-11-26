import {imageSimilarity, readSearchImage} from './image-search';

describe('Screenshot input', () => {
  it('rejects unsupported or oversized files before decoding', async () => {
    await expectAsync(readSearchImage(new File(['text'], 'notes.txt', {type: 'text/plain'}))).toBeRejectedWithError(/JPG or PNG/);
    await expectAsync(readSearchImage(new File([new Uint8Array(10 * 1024 * 1024 + 1)], 'large.png', {type: 'image/png'}))).toBeRejectedWithError(/10 MB/);
  });

  it('rejects files with an image MIME type and invalid image bytes', async () => {
    await expectAsync(readSearchImage(new File(['not an image'], 'broken.png', {type: 'image/png'}))).toBeRejectedWithError(/not a readable/);
  });

  it('decodes PNGs into raw base64 and visual descriptors', async () => {
    const canvas = document.createElement('canvas');
    canvas.width = 16; canvas.height = 16;
    canvas.getContext('2d')!.fillRect(0, 0, 16, 16);
    const blob = await new Promise<Blob>(resolve => canvas.toBlob(blob => resolve(blob!), 'image/png'));
    const image = await readSearchImage(new File([blob], 'screen.png', {type: 'image/png'}));
    expect(image.base64).not.toContain('data:');
    expect(image.descriptor.length).toBe(192);
    expect(imageSimilarity(image.descriptor, image.descriptor)).toBe(1);
  });
});
