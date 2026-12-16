import { useCallback, useEffect, useMemo, useState } from 'react';
import { DownloadIcon, FilmIcon, LoaderCircleIcon, PlayIcon, WandSparklesIcon } from 'lucide-react';
import { toast } from 'sonner';
import { useTranslation } from 'react-i18next';
import { Link } from '@tanstack/react-router';
import { Button } from '@/components/ui/button';
import { describeError } from '@/lib/api/client';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import {
  animationVideoUrl,
  cancelAnimationJob,
  generateAnimation,
  getAnimationStatus,
  listAnimationJobs,
  listAnimationStyles,
  renderAnimationStylePreview,
  streamAnimationJob,
  type AnimationJob,
  type AnimationStyle,
  type AnimationStatus,
} from '@/lib/api/animation';
import type { TaskEvent } from '@/lib/api/event-stream';

type StoryBeat = { title: string; visual: string; caption: string };

const STARTER_PROMPTS: ReadonlyArray<{ styleId: string; label: string; prompt: string }> = [
  {
    styleId: 'kurzgesagt',
    label: 'Kurzgesagt',
    prompt: 'Explain how stars create heavy elements in 4 bright, cosmic story beats.',
  },
  {
    styleId: 'map-route',
    label: '3D Map Route',
    prompt: 'Animate a scenic 18-minute, 12 km mountain pass drive to Kyoto.',
  },
  {
    styleId: 'graph',
    label: 'Graph',
    prompt: 'Show renewable energy adoption rising from 18% to 74% over five years.',
  },
];

function isStoryBeat(value: unknown): value is StoryBeat {
  if (!value || typeof value !== 'object') return false;
  const beat = value as Record<string, unknown>;
  return ['title', 'visual', 'caption'].every(
    (key) => typeof beat[key] === 'string',
  );
}

export function AnimationPage() {
  const { t } = useTranslation();
  const [styles, setStyles] = useState<AnimationStyle[]>([]);
  const [status, setStatus] = useState<AnimationStatus | null>(null);
  const [jobs, setJobs] = useState<AnimationJob[]>([]);
  const [selectedStyleId, setSelectedStyleId] = useState('');
  const [selectedProviderId, setSelectedProviderId] = useState('');
  const [selectedQuant, setSelectedQuant] = useState('Q4_K_M');
  const [prompt, setPrompt] = useState('');
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [videoUrl, setVideoUrl] = useState<string | null>(null);
  const [storyboard, setStoryboard] = useState<StoryBeat[]>([]);
  const [busy, setBusy] = useState(false);
  const [planning, setPlanning] = useState(false);
  const [progressPercent, setProgressPercent] = useState(0);
  const [progressDetail, setProgressDetail] = useState<string | null>(null);
  const [error, setError] = useState(false);
  const selectedStyle = useMemo(
    () => styles.find((style) => style.id === selectedStyleId) ?? null,
    [styles, selectedStyleId],
  );
  const refreshJobs = useCallback(async (signal?: AbortSignal) => {
    setJobs(await listAnimationJobs(signal));
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void Promise.all([
      listAnimationStyles(controller.signal),
      getAnimationStatus(controller.signal),
      listAnimationJobs(controller.signal),
    ])
      .then(([styleList, animationStatus, history]) => {
        setStyles(styleList);
        setStatus(animationStatus);
        setJobs(history);
        setSelectedStyleId(styleList.find((style) => style.supported)?.id ?? '');
        const defaultProvider = animationStatus.provider.id ?? '';
        setSelectedProviderId(defaultProvider);
        const wanProvider = animationStatus.providers?.find(
          (item) => item.id === 'wan-2.1-1.3b-gguf',
        );
        if (wanProvider?.selected_quant) setSelectedQuant(wanProvider.selected_quant);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!activeJobId) return;
    const controller = new AbortController();
    void streamAnimationJob(
      activeJobId,
      (event: TaskEvent) => {
        if (event.type === 'progress') {
          setPlanning(event.stage === 'planning');
          if (typeof event.percent === 'number') setProgressPercent(event.percent);
          if (typeof event.detail === 'string' && event.detail.trim())
            setProgressDetail(event.detail.trim());
        }
        if (event.type === 'storyboard' && Array.isArray(event.storyboard)) {
          setStoryboard(event.storyboard.filter(isStoryBeat));
          setProgressPercent((prev) => Math.max(prev, 25));
        }
        if (event.type === 'done') {
          setProgressPercent(100);
          if (typeof event.video_url === 'string')
            setVideoUrl(animationVideoUrl(event.video_url));
          if (Array.isArray(event.storyboard))
            setStoryboard(event.storyboard.filter(isStoryBeat));
        } else if (event.type === 'error') {
          setError(true);
        }
      },
      controller.signal,
    )
      .then(() => refreshJobs(controller.signal))
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setActiveJobId(null);
          setBusy(false);
          setPlanning(false);
        }
      });
    return () => controller.abort();
  }, [activeJobId, refreshJobs]);

  const startPreview = async (style: AnimationStyle) => {
    setSelectedStyleId(style.id);
    setVideoUrl(null);
    setStoryboard([]);
    setError(false);
    setBusy(true);
    setPlanning(false);
    setProgressPercent(10);
    setProgressDetail(null);
    try {
      setActiveJobId(await renderAnimationStylePreview(style.id));
    } catch (err) {
      toast.error(describeError(err));
      setError(true);
      setBusy(false);
      setPlanning(false);
    }
  };

  const activeProvider = useMemo(() => {
    const providers = status?.providers;
    if (providers && providers.length > 0) {
      return (
        providers.find((item) => item.id === selectedProviderId) ??
        status?.provider ??
        null
      );
    }
    return status?.provider ?? null;
  }, [selectedProviderId, status]);

  const isWanSelected = activeProvider?.id === 'wan-2.1-1.3b-gguf';

  const startGeneration = async () => {
    const provider = activeProvider;
    if (!selectedStyle?.supported || !provider?.ready || !provider.id || !prompt.trim()) return;
    setVideoUrl(null);
    setStoryboard([]);
    setError(false);
    setBusy(true);
    setPlanning(true);
    setProgressPercent(5);
    setProgressDetail(null);
    try {
      setActiveJobId(
        await generateAnimation({
          style_id: selectedStyle.id,
          prompt: prompt.trim(),
          confirmed_provider_id: provider.id,
          ...(isWanSelected ? { model_id: provider.id, quant: selectedQuant } : {}),
        }),
      );
    } catch (err) {
      toast.error(describeError(err));
      setError(true);
      setBusy(false);
      setPlanning(false);
    }
  };

  const cancelCurrentJob = async () => {
    if (!activeJobId) return;
    try {
      await cancelAnimationJob(activeJobId);
    } catch {
      setError(true);
    }
  };

  const openHistoryJob = (job: AnimationJob) => {
    setSelectedStyleId(job.style_id ?? '');
    setStoryboard(job.storyboard?.filter(isStoryBeat) ?? []);
    setVideoUrl(job.video_url ? animationVideoUrl(job.video_url) : null);
    setError(false);
  };

  const isReady = isWanSelected
    ? Boolean(status?.wan_renderer?.available ?? status?.renderer.available)
    : Boolean(status?.renderer.available);
  const canGenerate =
    isReady &&
    Boolean(activeProvider?.ready) &&
    Boolean(selectedStyle?.supported) &&
    Boolean(prompt.trim()) &&
    !busy;

  return (
    <main className="mx-auto flex h-full min-h-0 w-full max-w-7xl flex-col gap-6 overflow-y-auto p-4 md:p-8">
      <header className="flex items-start gap-3">
        <div className="rounded-xl bg-primary/10 p-3 text-primary">
          <WandSparklesIcon aria-hidden="true" className="size-6" />
        </div>
        <div>
          <h1 className="text-2xl font-semibold">{t('animationGeneration.title')}</h1>
          <p className="mt-1 text-sm text-muted-foreground">{t('homeUi.startCreating')}</p>
        </div>
      </header>

      {error && (
        <div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/5 p-3 text-sm">
          {t('common.error')}
        </div>
      )}
      {status && !isReady && (
        <div role="status" className="rounded-lg border border-border bg-muted/40 p-3 text-sm">
          <p className="font-medium">{t('settings.llmskills_needs_setup')}</p>
          <p className="mt-1 text-muted-foreground">{t('animationGeneration.rendererSetup')}</p>
        </div>
      )}
      {status && !activeProvider?.ready && (
        <div role="status" className="rounded-lg border border-border bg-muted/40 p-3 text-sm">
          <p className="font-medium">{t('settings.llmskills_needs_setup')}</p>
          {activeProvider?.reason && (
            <p className="mt-1 text-muted-foreground">{activeProvider.reason}</p>
          )}
          <Link
            to="/settings/models/$family"
            params={{ family: 'script_scene' }}
            className="mt-1 inline-block text-primary underline-offset-4 hover:underline"
          >
            {t('engineSidebar.script_scene')} · {t('modelSettings.models')}
          </Link>
        </div>
      )}

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.15fr)_minmax(22rem,0.85fr)]">
        <section className="flex min-w-0 flex-col gap-5">
          <div>
            <div className="mb-3 flex items-center justify-between gap-3">
              <h2 className="text-lg font-semibold">{t('clone.style')}</h2>
              <span className="text-xs text-muted-foreground">
                {styles.filter((style) => style.supported).length} / {styles.length}
              </span>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              {styles.map((style) => {
                const isSelected = selectedStyleId === style.id;
                return (
                  <article
                    key={style.id}
                    className={`rounded-xl border p-3 transition-colors ${
                      isSelected
                        ? 'border-primary bg-primary/5'
                        : 'border-border bg-card'
                    }`}
                  >
                    <button
                      type="button"
                      aria-pressed={isSelected}
                      disabled={!style.supported}
                      onClick={() => {
                        setSelectedStyleId(style.id);
                        setVideoUrl(null);
                        setStoryboard([]);
                      }}
                      className="flex min-h-12 w-full items-center gap-2 text-left text-sm font-medium disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      <FilmIcon aria-hidden="true" className="size-4 shrink-0 text-primary" />
                      <span className="min-w-0 flex-1">{style.name}</span>
                      {style.supported && (
                        <span className="text-xs font-normal text-muted-foreground">
                          {t('settings.llmskills_ready')}
                        </span>
                      )}
                    </button>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      className="mt-2"
                      disabled={!style.supported || !isReady || busy}
                      onClick={() => void startPreview(style)}
                    >
                      <PlayIcon aria-hidden="true" />
                      {t('dub.preview')}
                    </Button>
                    {!style.supported && (
                      <p className="mt-2 text-xs text-muted-foreground">
                        {t('animationGeneration.unavailableStyle')}
                      </p>
                    )}
                  </article>
                );
              })}
            </div>
          </div>

          <div className="flex flex-col gap-3 rounded-xl border border-border bg-card p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label htmlFor="animation-prompt" className="text-sm font-medium">
                {t('clone.prompt')}
              </label>
              <div className="flex flex-wrap gap-1.5">
                {STARTER_PROMPTS.map((starter) => {
                  const matchingStyle = styles.find((style) => style.id === starter.styleId);
                  return (
                    <Button
                      key={starter.styleId}
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={busy}
                      onClick={() => {
                        if (matchingStyle?.supported) setSelectedStyleId(matchingStyle.id);
                        setPrompt(starter.prompt);
                      }}
                    >
                      {matchingStyle?.name ?? starter.label}
                    </Button>
                  );
                })}
              </div>
            </div>
            <Textarea
              id="animation-prompt"
              value={prompt}
              onChange={(event) => setPrompt(event.currentTarget.value)}
              placeholder={STARTER_PROMPTS[0].prompt}
              maxLength={4000}
              rows={5}
              disabled={busy}
            />
            {status?.providers && status.providers.length > 1 && (
              <div className="flex flex-wrap items-center gap-2">
                <Select
                  value={activeProvider?.id ?? ''}
                  disabled={busy}
                  onValueChange={(value) => {
                    if (typeof value === 'string') setSelectedProviderId(value);
                  }}
                >
                  <SelectTrigger aria-label={t('modelSettings.models')}>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {status.providers.map((item) =>
                      item.id ? (
                        <SelectItem key={item.id} value={item.id}>
                          {item.name ?? item.id}
                        </SelectItem>
                      ) : null,
                    )}
                  </SelectContent>
                </Select>
                {isWanSelected && activeProvider?.quants && (
                  <Select
                    value={selectedQuant}
                    disabled={busy}
                    onValueChange={(value) => {
                      if (typeof value === 'string') setSelectedQuant(value);
                    }}
                  >
                    <SelectTrigger aria-label={t('ggufQuant.label')}>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {activeProvider.quants.map((q) => (
                        <SelectItem key={q.quant} value={q.quant}>
                          {q.quant} ({q.size_gb} GB)
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}
              </div>
            )}
            <p className="text-sm text-muted-foreground">
              {t('animationGeneration.templateNote')}
            </p>
            {activeProvider?.ready && activeProvider.name && (
              <p className="text-sm text-muted-foreground" role="note">
                {t('animationGeneration.providerNotice', {
                  provider: activeProvider.name,
                })}
              </p>
            )}
            {isWanSelected && activeProvider?.memory_preflight?.warning && (
              <p className="text-xs text-amber-600 dark:text-amber-400" role="note">
                {activeProvider.memory_preflight.warning}
              </p>
            )}
            <div className="flex flex-wrap items-center gap-2">
              <Button type="button" disabled={!canGenerate} onClick={() => void startGeneration()}>
                {busy ? (
                  <LoaderCircleIcon aria-hidden="true" className="animate-spin" />
                ) : (
                  <WandSparklesIcon aria-hidden="true" />
                )}
                {t('sfx.generate')}
              </Button>
              {activeJobId && (
                <Button type="button" variant="outline" onClick={() => void cancelCurrentJob()}>
                  {t('common.cancel')}
                </Button>
              )}
              {busy && (
                <div className="mt-2 w-full space-y-1.5" aria-live="polite">
                  <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
                    <span className="truncate">
                      {progressDetail ||
                        (planning
                          ? t('animationGeneration.planning')
                          : t('sfx.generating'))}
                    </span>
                    <span className="shrink-0 font-mono tabular-nums">{progressPercent}%</span>
                  </div>
                  <div
                    role="progressbar"
                    aria-valuenow={progressPercent}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    className="h-1.5 w-full overflow-hidden rounded-full bg-muted"
                  >
                    <div
                      className="h-full bg-primary transition-[width] duration-300"
                      style={{ width: `${Math.max(0, Math.min(100, progressPercent))}%` }}
                    />
                  </div>
                </div>
              )}
            </div>
          </div>
        </section>

        <section className="flex min-w-0 flex-col gap-5">
          <div className="rounded-xl border border-border bg-card p-4">
            <h2 className="mb-3 text-lg font-semibold">{t('videoExport.title')}</h2>
            {videoUrl ? (
              <>
                <video
                  key={videoUrl}
                  src={videoUrl}
                  controls
                  playsInline
                  className="aspect-video w-full rounded-lg bg-black"
                  aria-label={selectedStyle?.name ?? t('videoExport.title')}
                />
                <a
                  href={videoUrl}
                  download
                  className="mt-3 inline-flex items-center gap-2 text-sm font-medium text-primary hover:underline"
                >
                  <DownloadIcon aria-hidden="true" className="size-4" />
                  {t('clone.download')}
                </a>
              </>
            ) : (
              <div className="flex aspect-video items-center justify-center rounded-lg bg-muted/50 text-muted-foreground">
                <FilmIcon aria-hidden="true" className="size-8 opacity-60" />
              </div>
            )}
          </div>

          {storyboard.length > 0 && (
            <div className="rounded-xl border border-border bg-card p-4">
              <h2 className="mb-3 text-lg font-semibold">{t('projects.story')}</h2>
              <ol className="space-y-3">
                {storyboard.map((beat, index) => (
                  <li key={`${index}-${beat.title}`} className="border-l-2 border-primary/40 pl-3">
                    <h3 className="text-sm font-medium">{beat.title}</h3>
                    <p className="mt-1 text-sm text-muted-foreground">{beat.visual}</p>
                    <p className="mt-1 text-sm">{beat.caption}</p>
                  </li>
                ))}
              </ol>
            </div>
          )}

          <div className="rounded-xl border border-border bg-card p-4">
            <h2 className="mb-3 text-lg font-semibold">{t('clone.history_title')}</h2>
            {jobs.length === 0 ? (
              <p className="text-sm text-muted-foreground">{t('clone.history_empty')}</p>
            ) : (
              <ul className="max-h-64 space-y-1 overflow-y-auto">
                {jobs.map((job) => (
                  <li key={job.id}>
                    <button
                      type="button"
                      onClick={() => openHistoryJob(job)}
                      className="w-full rounded-md px-2 py-2 text-left text-sm hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    >
                      <span className="block font-medium">
                        {styles.find((style) => style.id === job.style_id)?.name ?? job.style_id}
                      </span>
                      <span className="block truncate text-muted-foreground">
                        {job.prompt ?? t('common.loading')}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>
      </div>
    </main>
  );
}
