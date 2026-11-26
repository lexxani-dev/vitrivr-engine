import {readSearchImage, SearchImage} from './image-search';
import {VideoItem, VideoMatch} from './video.model';

export interface SearchVideo {
  file: File;
  name: string;
  previewUrl: string;
  duration: number;
  frames: Array<SearchImage & {time: number}>;
}

function mediaEvent(video: HTMLVideoElement, event: string, action: () => void, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const cleanup = () => {
      clearTimeout(timer);
      video.removeEventListener(event, loaded);
      video.removeEventListener('error', failed);
      signal?.removeEventListener('abort', aborted);
    };
    const loaded = () => { cleanup(); resolve(); };
    const failed = () => { cleanup(); reject(new Error('Cannot read this video. Choose a browser-compatible MP4 or WebM file.')); };
    const aborted = () => { cleanup(); reject(new DOMException('Video reading cancelled.', 'AbortError')); };
    const timer = setTimeout(() => { cleanup(); reject(new Error('Reading the video timed out. Try a smaller MP4 or WebM file.')); }, 15000);
    video.addEventListener(event, loaded, {once: true});
    video.addEventListener('error', failed, {once: true});
    signal?.addEventListener('abort', aborted, {once: true});
    if (signal?.aborted) { aborted(); return; }
    try { action(); } catch (error) { cleanup(); reject(error); }
  });
}

/** Keep the original File for backend integrations; sample visual frames for the existing IMAGE API. */
export async function readSearchVideo(file: File, signal?: AbortSignal): Promise<SearchVideo> {
  const supported = ['video/mp4', 'video/webm'].includes(file.type) || (!file.type && /\.(mp4|webm)$/i.test(file.name));
  if (!supported) throw new Error('Choose an MP4 or WebM video.');
  if (file.size === 0) throw new Error('The video file is empty.');
  if (file.size > 100 * 1024 * 1024) throw new Error('Choose a video smaller than 100 MB.');
  if (signal?.aborted) throw new DOMException('Video reading cancelled.', 'AbortError');
  const previewUrl = URL.createObjectURL(file);
  const video = document.createElement('video');
  video.muted = true;
  video.playsInline = true;
  video.preload = 'auto';
  try {
    await mediaEvent(video, 'loadeddata', () => { video.src = previewUrl; video.load(); }, signal);
    const duration = video.duration;
    if (!Number.isFinite(duration) || duration <= 0 || !video.videoWidth || !video.videoHeight) {
      throw new Error('The video has no readable video frames.');
    }
    const canvas = document.createElement('canvas');
    canvas.width = Math.min(640, video.videoWidth);
    canvas.height = Math.max(1, Math.round(canvas.width * video.videoHeight / video.videoWidth));
    const context = canvas.getContext('2d');
    if (!context) throw new Error('Video search needs a browser with canvas support.');
    const frames: SearchVideo['frames'] = [];
    for (const fraction of [0.05, 0.275, 0.5, 0.725, 0.95]) {
      if (signal?.aborted) throw new DOMException('Video reading cancelled.', 'AbortError');
      const time = duration * fraction;
      await mediaEvent(video, 'seeked', () => { video.currentTime = time; }, signal);
      context.drawImage(video, 0, 0, canvas.width, canvas.height);
      const blob = await new Promise<Blob>((resolve, reject) => {
        canvas.toBlob(blob => blob ? resolve(blob) : reject(new Error('Cannot extract video frames.')), 'image/jpeg', 0.85);
      });
      const frame = await readSearchImage(new File([blob], `${file.name}-frame-${frames.length + 1}.jpg`, {type: 'image/jpeg'}));
      frames.push({...frame, time});
    }
    if (signal?.aborted) throw new DOMException('Video reading cancelled.', 'AbortError');
    return {file, name: file.name, previewUrl, duration, frames};
  } catch (error) {
    URL.revokeObjectURL(previewUrl);
    throw error;
  } finally {
    video.pause();
    video.removeAttribute('src');
    video.load();
  }
}

/** Keep the best frame score per segment and combine each video's returned timeline. */
export function mergeFrameMatches(groups: VideoMatch[][]): VideoMatch[] {
  const matches = new Map<string, VideoMatch>();
  const videos = new Map<string, VideoItem>();
  for (const match of groups.flat()) {
    let video = videos.get(match.video.id);
    if (!video) { video = {...match.video, segments: []}; videos.set(video.id, video); }
    for (const segment of match.video.segments) {
      if (!video.segments.some(existing => existing.id === segment.id)) video.segments.push(segment);
    }
    const key = JSON.stringify([video.id, match.segment.id]);
    if (!matches.has(key) || match.score > matches.get(key)!.score) matches.set(key, {...match, video});
  }
  videos.forEach(video => video.segments.sort((a, b) => a.start - b.start));
  return Array.from(matches.values()).sort((a, b) => b.score - a.score);
}
