import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { FilmIcon, LoaderCircleIcon, PlayIcon, SquareIcon, TrashIcon } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import {
  animationVideoUrl,
  cancelAnimationJob,
  deleteAnimationJob,
  generateAnimation,
  getAnimationStatus,
  listAnimationStyles,
  renderAnimationStylePreview,
  streamAnimationJob,
  type AnimationStatus,
  type AnimationStyle,
} from '@/lib/api/animation';
import { describeError } from '@/lib/api/client';
import type { Draft, LineVisual } from './longform-session';
import { ChoiceList } from './story-chips';

type Line = Draft['lines'][number];

const DEFAULT_STYLE_ID = 'kurzgesagt';

export function buildSynchronizedVisualPrompt(
  visualPrompt: string,
  lineText: string,
  speakerName?: string,
  targetDuration?: number,
): string {
  const cleanVisual = visualPrompt.trim();
  const cleanSpeech = lineText.trim();
  if (!cleanVisual && !cleanSpeech) return '';
  if (!cleanSpeech || cleanVisual === cleanSpeech) return cleanVisual || cleanSpeech;
  const speaker = speakerName?.trim() || 'Narrator';
  const durationNote =
    targetDuration && targetDuration > 0 ? ` (~${targetDuration.toFixed(1)}s)` : '';
  return `${cleanVisual}\n\nSynchronize with ${speaker} speech${durationNote}: "${cleanSpeech}"`;
}

/** Delete cached animation outputs on the backend for any visual jobs in `lines`. */
export async function cleanupVisualCache(lines: ReadonlyArray<Line>): Promise<void> {
  const jobIds = Array.from(
    new Set(
      lines
        .map((line) => line.visual?.jobId)
        .filter((id): id is string => typeof id === 'string' && id.length > 0),
    ),
  );
  if (jobIds.length === 0) return;
  await Promise.allSettled(jobIds.map((jobId) => deleteAnimationJob(jobId)));
}

/**
 * Per-line visual generator & previewer: lets every narrator/speaker line
 * attach an animated MP4 scene rendered by the local HyperFrames pipeline.
 */
export function LineVisualControl({
  line,
  disabled,
  targetDuration,
  speakerName,
  onUpdate,
}: {
  line: Line;
  disabled: boolean;
  targetDuration?: number;
  speakerName?: string;
  onUpdate: (patch: Partial<Line>) => void;
}) {
  const { t } = useTranslation();
  const [styles, setStyles] = useState<AnimationStyle[]>([]);
  const [status, setStatus] = useState<AnimationStatus | null>(null);
  const [styleId, setStyleId] = useState(line.visual?.styleId || DEFAULT_STYLE_ID);
  const [prompt, setPrompt] = useState(line.visual?.prompt || line.text);
  const [busy, setBusy] = useState(false);
  const [progressPercent, setProgressPercent] = useState(0);
  const [progressDetail, setProgressDetail] = useState<string | null>(null);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const streamController = useRef<AbortController | null>(null);

  useEffect(() => {
    setStyleId(line.visual?.styleId || DEFAULT_STYLE_ID);
    setPrompt(line.visual?.prompt || line.text);
  }, [line.id, line.visual?.styleId, line.visual?.prompt, line.text]);

  useEffect(() => {
    const controller = new AbortController();
    void Promise.all([
      listAnimationStyles(controller.signal),
      getAnimationStatus(controller.signal),
    ])
      .then(([styleList, animStatus]) => {
        const supported = styleList.filter((s) => s.supported);
        setStyles(supported);
        setStatus(animStatus);
        if (supported.length > 0 && !supported.some((s) => s.id === styleId)) {
          setStyleId(supported[0].id);
        }
      })
      .catch(() => {
        /* Backend or animation routes may be offline in tests/setup. */
      });
    return () => controller.abort();
  }, []);

  useEffect(() => () => streamController.current?.abort(), []);

  const rendererReady = status?.renderer.available ?? true;
  const providerId = status?.provider.ready ? status.provider.id : null;

  const runJob = async (mode: 'generate' | 'preview') => {
    if (disabled || busy) return;
    const rawVisual = (prompt.trim() || line.text.trim()).slice(0, 4000);
    const effectivePrompt = buildSynchronizedVisualPrompt(
      rawVisual,
      line.text,
      speakerName,
      targetDuration,
    ).slice(0, 4000);
    const roundedDuration =
      targetDuration && targetDuration > 0 ? Math.round(targetDuration * 100) / 100 : undefined;
    if (mode === 'generate' && (!effectivePrompt || !providerId)) return;

    streamController.current?.abort();
    const controller = new AbortController();
    streamController.current = controller;
    setBusy(true);
    setProgressPercent(5);
    setProgressDetail(null);
    setError(null);
    try {
      const taskId =
        mode === 'generate'
          ? await generateAnimation({
              style_id: styleId,
              prompt: effectivePrompt,
              confirmed_provider_id: providerId!,
              ...(roundedDuration ? { target_duration: roundedDuration } : {}),
            })
          : await renderAnimationStylePreview(styleId);
      setActiveJobId(taskId);
      await streamAnimationJob(
        taskId,
        (event) => {
          if (event.type === 'progress') {
            if (typeof event.percent === 'number') setProgressPercent(event.percent);
            if (typeof event.detail === 'string' && event.detail.trim()) {
              setProgressDetail(event.detail.trim());
            }
          } else if (event.type === 'done' && typeof event.video_url === 'string') {
            setProgressPercent(100);
            const nextVisual: LineVisual = {
              styleId,
              prompt: rawVisual,
              jobId: taskId,
              videoUrl: event.video_url,
              duration:
                typeof event.duration === 'number' ? event.duration : roundedDuration,
            };
            onUpdate({ visual: nextVisual });
          } else if (event.type === 'error') {
            setError(typeof event.reason === 'string' ? event.reason : t('common.error'));
          }
        },
        controller.signal,
      );
    } catch (cause) {
      if (!controller.signal.aborted) {
        setError(describeError(cause));
      }
    } finally {
      if (streamController.current === controller) {
        streamController.current = null;
        setBusy(false);
        setActiveJobId(null);
      }
    }
  };

  const stopJob = () => {
    streamController.current?.abort();
    if (activeJobId) {
      void cancelAnimationJob(activeJobId).catch(() => {});
    }
    setBusy(false);
    setActiveJobId(null);
  };

  return (
    <div data-slot="line-visual-control" className="space-y-2">
      {styles.length > 0 && (
        <ChoiceList
          label={t('clone.style')}
          options={styles.map((s) => ({ id: s.id, name: s.name }))}
          value={styleId}
          disabled={disabled || busy}
          onSelect={(id) => {
            setStyleId(id);
            if (line.visual) {
              onUpdate({ visual: { ...line.visual, styleId: id } });
            }
          }}
        />
      )}

      <Textarea
        aria-label={t('stories.visualPlaceholder')}
        placeholder={t('stories.visualPlaceholder')}
        rows={2}
        className="min-h-14 resize-y text-xs"
        value={prompt}
        disabled={disabled || busy}
        onChange={(e) => setPrompt(e.target.value)}
      />

      {!rendererReady && status?.renderer.reason && (
        <p className="text-[11px] text-muted-foreground">{status.renderer.reason}</p>
      )}

      {error && (
        <p role="alert" className="text-[11px] text-destructive">
          {error}
        </p>
      )}

      <div className="flex flex-wrap items-center gap-1.5">
        {busy ? (
          <Button type="button" size="xs" variant="secondary" onClick={stopJob}>
            <SquareIcon className="size-3" aria-hidden="true" />
            {t('common.stop')}
          </Button>
        ) : (
          <>
            <Button
              type="button"
              size="xs"
              variant="secondary"
              disabled={disabled || !rendererReady || !providerId || !prompt.trim()}
              onClick={() => void runJob('generate')}
            >
              <FilmIcon className="size-3" aria-hidden="true" />
              {t('nav.animate')}
            </Button>
            <Button
              type="button"
              size="xs"
              variant="ghost"
              disabled={disabled || !rendererReady}
              onClick={() => void runJob('preview')}
            >
              <PlayIcon className="size-3" aria-hidden="true" />
              {t('dub.preview')}
            </Button>
          </>
        )}
        {line.visual && !busy && (
          <Button
            type="button"
            size="xs"
            variant="ghost"
            disabled={disabled}
            onClick={() => onUpdate({ visual: undefined })}
          >
            <TrashIcon className="size-3" aria-hidden="true" />
            {t('common.remove')}
          </Button>
        )}
      </div>

      {busy && (
        <div role="status" className="space-y-1 text-[11px] text-muted-foreground">
          <div className="flex items-center justify-between gap-1.5">
            <span className="flex min-w-0 items-center gap-1.5 truncate">
              <LoaderCircleIcon className="size-3 shrink-0 animate-spin" aria-hidden="true" />
              <span className="truncate">{progressDetail || t('common.loading')}</span>
            </span>
            <span className="shrink-0 font-mono tabular-nums">{progressPercent}%</span>
          </div>
          <div
            role="progressbar"
            aria-valuenow={progressPercent}
            aria-valuemin={0}
            aria-valuemax={100}
            className="h-1 w-full overflow-hidden rounded-full bg-muted"
          >
            <div
              className="h-full bg-primary transition-[width] duration-300"
              style={{ width: `${Math.max(0, Math.min(100, progressPercent))}%` }}
            />
          </div>
        </div>
      )}

      {line.visual?.videoUrl && (
        <video
          data-slot="line-visual-video"
          controls
          playsInline
          preload="metadata"
          className="w-full rounded-md border border-border/60 bg-black"
          src={animationVideoUrl(line.visual.videoUrl)}
        />
      )}
    </div>
  );
}
