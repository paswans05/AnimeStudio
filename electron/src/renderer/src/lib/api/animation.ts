import { apiJson, apiPath } from './client';
import { consumeTaskStream, type TaskEvent } from './event-stream';

export interface AnimationStyle {
  id: string;
  name: string;
  aliases: string[];
  supported: boolean;
  unavailable_reason: string | null;
}

export interface AnimationProviderQuant {
  quant: string;
  file: string;
  size_gb: number;
  installed: boolean;
}

export interface AnimationProviderStatus {
  id: string | null;
  name: string | null;
  local: boolean | null;
  ready: boolean;
  reason: string | null;
  selected_quant?: string;
  installed_quants?: string[];
  quants?: AnimationProviderQuant[];
  memory_preflight?: {
    ok: boolean;
    warning: string | null;
  };
}

export interface AnimationStatus {
  renderer: {
    available: boolean;
    reason: string | null;
    browser: string | null;
  };
  wan_renderer?: {
    available: boolean;
    reason: string | null;
    ffmpeg?: string;
  };
  provider: AnimationProviderStatus;
  providers?: AnimationProviderStatus[];
  active_video_pack?: {
    tier: string;
    models: string[];
    quant?: string | null;
  } | null;
}

export interface AnimationJob {
  id: string;
  status: string;
  created_at: number;
  style_id: string | null;
  prompt: string | null;
  title?: string | null;
  tier?: string | null;
  model_id?: string | null;
  resolution?: string | null;
  aspect_ratio?: string | null;
  fps?: number | null;
  preview: boolean;
  storyboard: Array<{ title: string; visual: string; caption: string }> | null;
  error: string | null;
  video_url: string | null;
  duration: number | null;
}

export interface AnimationGenerateInput {
  style_id: string;
  prompt: string;
  confirmed_provider_id: string;
  target_duration?: number;
  model_id?: string;
  quant?: string;
  tier?: string;
  title?: string;
  negative_prompt?: string;
  aspect_ratio?: string;
  resolution?: string;
  fps?: number;
  voiceover_language?: string;
  captions?: boolean;
  reference_image?: string;
}

const jsonPost = (body?: unknown): RequestInit => ({
  method: 'POST',
  ...(body === undefined ? {} : { body: JSON.stringify(body) }),
});

export async function listAnimationStyles(signal?: AbortSignal): Promise<AnimationStyle[]> {
  const { styles } = await apiJson<{ styles: AnimationStyle[] }>('/animation/styles', { signal });
  return styles;
}

export function getAnimationStatus(signal?: AbortSignal): Promise<AnimationStatus> {
  return apiJson<AnimationStatus>('/animation/status', { signal });
}

export async function listAnimationJobs(signal?: AbortSignal): Promise<AnimationJob[]> {
  const { jobs } = await apiJson<{ jobs: AnimationJob[] }>('/animation/jobs', { signal });
  return jobs;
}

export async function generateAnimation(input: AnimationGenerateInput): Promise<string> {
  const { task_id } = await apiJson<{ task_id: string }>('/animation/generate', jsonPost(input));
  return task_id;
}

export async function renderAnimationStylePreview(styleId: string): Promise<string> {
  const { task_id } = await apiJson<{ task_id: string }>(
    `/animation/styles/${encodeURIComponent(styleId)}/preview`,
    jsonPost(),
  );
  return task_id;
}

export async function cancelAnimationJob(jobId: string): Promise<void> {
  await apiJson<{ cancelled: boolean }>(
    `/animation/jobs/${encodeURIComponent(jobId)}/cancel`,
    jsonPost(),
  );
}

export async function deleteAnimationJob(jobId: string): Promise<void> {
  await apiJson<{ deleted: boolean }>(
    `/animation/jobs/${encodeURIComponent(jobId)}`,
    { method: 'DELETE' },
  );
}

export function animationVideoUrl(path: string): string {
  return apiPath(path);
}

export function streamAnimationJob(
  jobId: string,
  onEvent: (event: TaskEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  return consumeTaskStream(`/tasks/stream/${encodeURIComponent(jobId)}`, (event) => {
    onEvent(event);
    return ['done', 'error', 'cancelled'].includes(event.type);
  }, signal);
}
