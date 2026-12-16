import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AudioLinesIcon,
  BookmarkPlusIcon,
  ChevronRightIcon,
  ClockIcon,
  DownloadIcon,
  FilmIcon,
  ImagePlusIcon,
  LanguagesIcon,
  LayersIcon,
  LoaderCircleIcon,
  PauseIcon,
  PlayIcon,
  RefreshCwIcon,
  SlidersHorizontalIcon,
  SparklesIcon,
  TimerIcon,
  Trash2Icon,
  TypeIcon,
  WandSparklesIcon,
  XIcon,
} from 'lucide-react';
import { toast } from 'sonner';
import { useTranslation } from 'react-i18next';
import { Link } from '@tanstack/react-router';
import { WorkspaceHeader } from '@/components/app-shell/workspace-header';
import { SecondarySidebar } from '@/components/workspace-sidebar';
import { Button, buttonVariants } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Switch } from '@/components/ui/switch';
import { Textarea } from '@/components/ui/textarea';
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group';
import { SETTING_FIELD, SettingRow } from '@/features/longform/setting-row';
import { SettingsSection } from '@/features/longform/settings-section';
import { InfoTip } from '@/features/longform/story-chips';
import { apiJson, describeError } from '@/lib/api/client';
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
import { performanceTiers, type PerformanceTier } from '@/hooks/use-performance-profile';
import { cn } from '@/lib/utils';

type StoryBeat = { title: string; visual: string; caption: string };

const ASPECT_RATIOS = ['16:9', '9:16', '1:1'] as const;
const RESOLUTIONS = ['480p', '720p', '1080p'] as const;
const DURATIONS = [4, 5, 8, 10, 15] as const;
const FPS_OPTIONS = [16, 24, 30] as const;
const VOICEOVER_LANGS = ['none', 'hindi', 'hinglish', 'english'] as const;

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
  return ['title', 'visual', 'caption'].every((key) => typeof beat[key] === 'string');
}

export function AnimationPage() {
  const { t } = useTranslation();
  const [styles, setStyles] = useState<AnimationStyle[]>([]);
  const [status, setStatus] = useState<AnimationStatus | null>(null);
  const [jobs, setJobs] = useState<AnimationJob[]>([]);
  const [selectedStyleId, setSelectedStyleId] = useState('');
  const [selectedProviderId, setSelectedProviderId] = useState('');
  const [selectedQuant, setSelectedQuant] = useState('Q4_K_M');

  const [videoTitle, setVideoTitle] = useState('');
  const [selectedTier, setSelectedTier] = useState<PerformanceTier | null>(null);
  const [aspectRatio, setAspectRatio] = useState<string>('16:9');
  const [resolution, setResolution] = useState<string>('480p');
  const [durationSec, setDurationSec] = useState<number>(5);
  const [fps, setFps] = useState<number>(16);
  const [negativePrompt, setNegativePrompt] = useState('');
  const [voiceoverLang, setVoiceoverLang] = useState<string>('none');
  const [captionsEnabled, setCaptionsEnabled] = useState<boolean>(true);
  const [referenceImage, setReferenceImage] = useState<string | null>(null);

  const [prompt, setPrompt] = useState('');
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [videoUrl, setVideoUrl] = useState<string | null>(null);
  const [videoDuration, setVideoDuration] = useState<number | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [savingProject, setSavingProject] = useState(false);
  const [storyboard, setStoryboard] = useState<StoryBeat[]>([]);
  const [busy, setBusy] = useState(false);
  const [planning, setPlanning] = useState(false);
  const [progressPercent, setProgressPercent] = useState(0);
  const [progressDetail, setProgressDetail] = useState<string | null>(null);
  const [error, setError] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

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
        const packTier = animationStatus.active_video_pack?.tier as PerformanceTier | undefined;
        if (packTier && performanceTiers.includes(packTier)) setSelectedTier(packTier);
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
          if (typeof event.detail === 'string' && event.detail.trim()) setProgressDetail(event.detail);
        } else if (event.type === 'complete') {
          setVideoUrl(typeof event.output === 'string' ? animationVideoUrl(event.output) : null);
          const meta =
            event.metadata && typeof event.metadata === 'object'
              ? (event.metadata as Record<string, unknown>)
              : {};
          const rawDuration = meta.duration;
          setVideoDuration(typeof rawDuration === 'number' ? rawDuration : null);
          const rawBeats = meta.storyboard;
          setStoryboard(Array.isArray(rawBeats) ? rawBeats.filter(isStoryBeat) : []);
          setBusy(false);
          setPlanning(false);
          setProgressPercent(100);
          setActiveJobId(null);
          void refreshJobs();
        } else if (event.type === 'error' || event.type === 'cancelled') {
          if (event.type === 'error') {
            toast.error(event.error || t('common.error'));
          }
          setBusy(false);
          setPlanning(false);
          setActiveJobId(null);
          void refreshJobs();
        }
      },
      controller.signal,
    ).catch(() => {
      if (!controller.signal.aborted) {
        setBusy(false);
        setPlanning(false);
        setActiveJobId(null);
      }
    });
    return () => controller.abort();
  }, [activeJobId, refreshJobs, t]);

  const providers = useMemo(() => status?.providers ?? [], [status]);
  const selectedProvider = useMemo(
    () => providers.find((item) => item.id === selectedProviderId) ?? null,
    [providers, selectedProviderId],
  );
  const isWanSelected = selectedProviderId === 'wan-2.1-1.3b-gguf';
  const availableQuants = selectedProvider?.quants ?? ['Q4_K_M', 'Q5_K_M'];

  const handleReferenceImage = (file: File | undefined) => {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === 'string') setReferenceImage(reader.result);
    };
    reader.readAsDataURL(file);
  };

  const handleGenerate = async () => {
    const trimmedPrompt = prompt.trim();
    if (!trimmedPrompt || !selectedStyleId) return;
    setBusy(true);
    setPlanning(true);
    setProgressPercent(0);
    setProgressDetail(null);
    setIsPlaying(false);
    try {
      const hasCustomSettings = Boolean(
        videoTitle.trim() ||
          selectedTier ||
          negativePrompt.trim() ||
          voiceoverLang !== 'none' ||
          referenceImage ||
          aspectRatio !== '16:9' ||
          resolution !== '480p' ||
          durationSec !== 5 ||
          fps !== 16 ||
          (selectedProviderId && selectedProviderId !== status?.provider.id),
      );
      const jobId = await generateAnimation({
        style_id: selectedStyleId,
        prompt: trimmedPrompt,
        confirmed_provider_id: selectedProviderId || status?.provider.id || undefined,
        ...(hasCustomSettings
          ? {
              provider_id: selectedProviderId || undefined,
              quant: isWanSelected ? selectedQuant : undefined,
              title: videoTitle.trim() || undefined,
              tier: selectedTier ?? undefined,
              aspect_ratio: aspectRatio,
              resolution,
              target_duration: durationSec,
              fps,
              negative_prompt: negativePrompt.trim() || undefined,
              voiceover_language: voiceoverLang !== 'none' ? voiceoverLang : undefined,
              captions: captionsEnabled,
              reference_image: referenceImage ?? undefined,
            }
          : {}),
      });
      setActiveJobId(jobId);
      setJobs((current) => [
        {
          id: jobId,
          prompt: trimmedPrompt,
          style_id: selectedStyleId,
          title: videoTitle.trim() || null,
          tier: selectedTier ?? null,
          resolution,
          aspect_ratio: aspectRatio,
          fps,
          status: 'queued',
        },
        ...current,
      ]);
    } catch (caught) {
      setBusy(false);
      setPlanning(false);
      toast.error(describeError(caught));
    }
  };

  const handlePreviewStyle = async (styleId: string) => {
    setBusy(true);
    setPlanning(false);
    setProgressPercent(0);
    setProgressDetail(null);
    try {
      const jobId = await renderAnimationStylePreview(styleId);
      setActiveJobId(jobId);
    } catch (caught) {
      setBusy(false);
      toast.error(describeError(caught));
    }
  };

  const handleStop = async () => {
    if (!activeJobId) return;
    try {
      await cancelAnimationJob(activeJobId);
      setBusy(false);
      setPlanning(false);
      setActiveJobId(null);
      await refreshJobs();
    } catch (caught) {
      toast.error(describeError(caught));
    }
  };

  const handleSaveToProjects = async () => {
    if (!videoUrl) return;
    setSavingProject(true);
    try {
      await apiJson('/projects', {
        method: 'POST',
        body: JSON.stringify({
          title: videoTitle.trim() || prompt.trim().slice(0, 60) || t('motionBrief.videoTitlePlaceholder'),
          kind: 'motion-brief',
          output: videoUrl,
          metadata: {
            style_id: selectedStyleId,
            provider_id: selectedProviderId,
            tier: selectedTier,
            resolution,
            aspect_ratio: aspectRatio,
            fps,
            duration: videoDuration ?? durationSec,
          },
        }),
      });
      toast.success(t('motionBrief.savedToProjects'));
    } catch (caught) {
      toast.error(describeError(caught));
    } finally {
      setSavingProject(false);
    }
  };

  const togglePlayPause = () => {
    const el = videoRef.current;
    if (!el) return;
    if (el.paused) {
      void el.play();
      setIsPlaying(true);
    } else {
      el.pause();
      setIsPlaying(false);
    }
  };

  const rendererUnavailable = status !== null && !status.renderer.available;
  const localProviderMissing =
    status !== null &&
    (selectedProvider ? !selectedProvider.ready : !status.provider.ready) &&
    selectedTier !== 'fast' &&
    selectedTier !== 'balanced';

  const canGenerate =
    !busy &&
    !rendererUnavailable &&
    Boolean(prompt.trim()) &&
    Boolean(selectedStyle?.supported);

  const selectedModelLabel = selectedProvider
    ? `${selectedProvider.name}${isWanSelected ? ` (${selectedQuant})` : ''}`
    : status?.provider.name ?? 'AnimeStudio Local';

  const generateFooter = (
    <div className="flex min-w-0 flex-col gap-2">
      {busy ? (
        <>
          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-xs text-muted-foreground">
              <span className="flex items-center gap-1.5 truncate">
                <LoaderCircleIcon className="size-3.5 shrink-0 animate-spin" />
                <span className="truncate">
                  {progressDetail ??
                    (planning
                      ? t('animationGeneration.planning')
                      : t('animationGeneration.rendering'))}
                </span>
              </span>
              <span className="shrink-0 tabular-nums">{Math.round(progressPercent)}%</span>
            </div>
            <div
              role="progressbar"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(progressPercent)}
              className="h-1.5 w-full overflow-hidden rounded-full bg-muted"
            >
              <div
                className="h-full bg-primary transition-[width] duration-200"
                style={{ width: `${Math.max(4, Math.min(100, progressPercent))}%` }}
              />
            </div>
          </div>
          {activeJobId && (
            <Button type="button" variant="outline" className="w-full" onClick={() => void handleStop()}>
              {t('common.stop')}
            </Button>
          )}
        </>
      ) : (
        <>
          {!prompt.trim() && (
            <p className="text-xs text-muted-foreground">
              {t('motionBrief.promptEmptyHint')}
            </p>
          )}
          <Button
            type="button"
            className="w-full"
            disabled={!canGenerate}
            onClick={() => void handleGenerate()}
          >
            {t('sfx.generate')}
          </Button>
        </>
      )}
    </div>
  );

  const historyPane = (
    <div className="studio-scrollbar min-h-0 flex-1 space-y-2 overflow-y-auto p-3.5 text-[13px]">
      {jobs.length === 0 ? (
        <p className="py-6 text-center text-xs text-muted-foreground">
          {t('motionBrief.noHistory')}
        </p>
      ) : (
        jobs.map((job) => (
          <div
            key={job.id}
            className="studio-panel space-y-1 p-2.5 text-xs transition-colors hover:border-border"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="truncate font-medium text-foreground">
                {job.title || job.prompt}
              </span>
              <span className="shrink-0 text-[11px] uppercase text-muted-foreground">
                {job.status}
              </span>
            </div>
            <div className="flex items-center justify-between gap-2 text-[11px] text-muted-foreground">
              <span className="truncate">
                {job.style_id}
                {job.tier ? ` · ${job.tier.toUpperCase()}` : ''}
                {job.resolution ? ` · ${job.resolution}` : ''}
              </span>
              {job.output && (
                <button
                  type="button"
                  className="font-medium text-primary hover:underline"
                  onClick={() => setVideoUrl(animationVideoUrl(job.output!))}
                >
                  {t('common.open')}
                </button>
              )}
            </div>
          </div>
        ))
      )}
    </div>
  );

  return (
    <div className="flex h-full min-h-0 flex-col">
      <WorkspaceHeader>
        <h1 className="text-sm font-medium">{t('nav.motion_brief')}</h1>
        <Link
          to="/animate"
          className={cn(buttonVariants({ variant: 'ghost', size: 'sm' }), 'ms-auto')}
        >
          <AudioLinesIcon />
          {t('nav.animate')}
        </Link>
      </WorkspaceHeader>

      <div className="flex min-h-0 flex-1 @max-[40rem]:flex-col">
        <SecondarySidebar
          title={t('nav.motion_brief')}
          icon={FilmIcon}
          size="wide"
          variant="controls"
          footer={generateFooter}
          library={historyPane}
          libraryLabel={t('motionBrief.history')}
          onCollapsedChange={setSidebarCollapsed}
          className="space-y-1"
        >
          {/* Top settings panel matching BookBasics */}
          <div data-slot="motion-brief-basics" className="studio-panel space-y-1 p-2.5">
            <SettingRow icon={TypeIcon} label={t('motionBrief.videoTitle')}>
              <Input
                aria-label={t('motionBrief.videoTitle')}
                className={SETTING_FIELD}
                value={videoTitle}
                onChange={(event) => setVideoTitle(event.target.value)}
                placeholder={t('motionBrief.videoTitlePlaceholder')}
                disabled={busy}
              />
            </SettingRow>

            <SettingRow icon={WandSparklesIcon} label={t('motionBrief.videoPack')}>
              <ToggleGroup
                aria-label={t('motionBrief.videoPack')}
                value={selectedTier ? [selectedTier] : []}
                disabled={busy}
                onValueChange={(values) => {
                  const next = performanceTiers.find((tier) => tier === values[0]);
                  if (next) setSelectedTier(next);
                }}
                spacing={0}
                className="grid h-7 w-full grid-cols-4 gap-0.5 rounded-md bg-muted/40 p-0.5"
              >
                {performanceTiers.map((tier) => (
                  <ToggleGroupItem
                    key={tier}
                    value={tier}
                    size="sm"
                    className="h-6 w-full rounded px-1 text-[10px] font-medium uppercase text-muted-foreground hover:bg-background/60 aria-pressed:bg-background aria-pressed:text-foreground aria-pressed:shadow-sm"
                  >
                    {t(`performanceProfile.${tier}`)}
                  </ToggleGroupItem>
                ))}
              </ToggleGroup>
            </SettingRow>

            {providers.length > 0 && (
              <SettingRow icon={FilmIcon} label={t('motionBrief.videoModel')}>
                <Select
                  value={selectedProviderId}
                  onValueChange={(value) => {
                    if (value) setSelectedProviderId(value);
                  }}
                  disabled={busy}
                >
                  <SelectTrigger
                    aria-label={t('motionBrief.videoModel')}
                    className={SETTING_FIELD}
                  >
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {providers.map((provider) => (
                      <SelectItem key={provider.id} value={provider.id}>
                        {provider.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </SettingRow>
            )}

            {isWanSelected && (
              <SettingRow icon={SlidersHorizontalIcon} label={t('animationGeneration.quantLabel')}>
                <Select
                  value={selectedQuant}
                  onValueChange={(value) => {
                    if (value) setSelectedQuant(value);
                  }}
                  disabled={busy}
                >
                  <SelectTrigger
                    aria-label={t('animationGeneration.quantLabel')}
                    className={SETTING_FIELD}
                  >
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {availableQuants.map((quant) => (
                      <SelectItem key={quant} value={quant}>
                        {quant}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </SettingRow>
            )}

            <SettingRow icon={LayersIcon} label={t('motionBrief.aspectRatio')}>
              <ToggleGroup
                aria-label={t('motionBrief.aspectRatio')}
                value={[aspectRatio]}
                disabled={busy}
                onValueChange={(values) => {
                  const next = ASPECT_RATIOS.find((ratio) => ratio === values[0]);
                  if (next) setAspectRatio(next);
                }}
                spacing={0}
                className="grid h-7 w-full grid-cols-3 gap-0.5 rounded-md bg-muted/40 p-0.5"
              >
                {ASPECT_RATIOS.map((ratio) => (
                  <ToggleGroupItem
                    key={ratio}
                    value={ratio}
                    size="sm"
                    className="h-6 w-full rounded text-[11px] text-muted-foreground hover:bg-background/60 aria-pressed:bg-background aria-pressed:text-foreground aria-pressed:shadow-sm"
                  >
                    {ratio}
                  </ToggleGroupItem>
                ))}
              </ToggleGroup>
            </SettingRow>

            <SettingRow icon={SparklesIcon} label={t('motionBrief.resolution')}>
              <ToggleGroup
                aria-label={t('motionBrief.resolution')}
                value={[resolution]}
                disabled={busy}
                onValueChange={(values) => {
                  const next = RESOLUTIONS.find((res) => res === values[0]);
                  if (next) setResolution(next);
                }}
                spacing={0}
                className="grid h-7 w-full grid-cols-3 gap-0.5 rounded-md bg-muted/40 p-0.5"
              >
                {RESOLUTIONS.map((res) => (
                  <ToggleGroupItem
                    key={res}
                    value={res}
                    size="sm"
                    className="h-6 w-full rounded text-[11px] text-muted-foreground hover:bg-background/60 aria-pressed:bg-background aria-pressed:text-foreground aria-pressed:shadow-sm"
                  >
                    {res}
                  </ToggleGroupItem>
                ))}
              </ToggleGroup>
            </SettingRow>

            <SettingRow icon={ClockIcon} label={t('motionBrief.duration')}>
              <Select
                value={String(durationSec)}
                onValueChange={(value) => {
                  if (value) setDurationSec(Number(value));
                }}
                disabled={busy}
              >
                <SelectTrigger aria-label={t('motionBrief.duration')} className={SETTING_FIELD}>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {DURATIONS.map((sec) => (
                    <SelectItem key={sec} value={String(sec)}>
                      {sec}s
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </SettingRow>

            <SettingRow icon={TimerIcon} label={t('motionBrief.fps')}>
              <Select
                value={String(fps)}
                onValueChange={(value) => {
                  if (value) setFps(Number(value));
                }}
                disabled={busy}
              >
                <SelectTrigger aria-label={t('motionBrief.fps')} className={SETTING_FIELD}>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {FPS_OPTIONS.map((rate) => (
                    <SelectItem key={rate} value={String(rate)}>
                      {rate} FPS
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </SettingRow>
          </div>

          {/* Collapsible Animation Style section */}
          <SettingsSection
            title={t('motionBrief.animationStyle')}
            icon={SparklesIcon}
            meta={selectedStyle?.name}
          >
            <div className="space-y-1">
              {styles.map((style) => {
                const selected = style.id === selectedStyleId;
                return (
                  <div
                    key={style.id}
                    className={cn(
                      'flex items-center justify-between gap-2 rounded-md px-2 py-1.5 text-xs',
                      selected ? 'bg-primary/15 text-foreground' : 'text-muted-foreground hover:bg-muted/40',
                    )}
                  >
                    <button
                      type="button"
                      disabled={!style.supported || busy}
                      className="min-w-0 flex-1 truncate text-left font-medium disabled:opacity-50"
                      onClick={() => {
                        setSelectedStyleId(style.id);
                        if (!prompt.trim()) {
                          const starter = STARTER_PROMPTS.find((item) => item.styleId === style.id);
                          if (starter) setPrompt(starter.prompt);
                        }
                      }}
                    >
                      {style.name}
                    </button>
                    {style.supported ? (
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="h-6 px-2 text-[11px]"
                        disabled={busy || rendererUnavailable}
                        onClick={() => void handlePreviewStyle(style.id)}
                      >
                        {t('dub.preview')}
                      </Button>
                    ) : (
                      <span className="shrink-0 text-[10px]">
                        {t('animationGeneration.unavailableStyle')}
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
          </SettingsSection>

          {/* Collapsible Advanced Settings section */}
          <SettingsSection
            title={t('motionBrief.advancedSettings')}
            icon={SlidersHorizontalIcon}
            meta={voiceoverLang !== 'none' ? voiceoverLang : undefined}
          >
            <SettingRow icon={LanguagesIcon} label={t('motionBrief.voiceoverLanguage')}>
              <Select
                value={voiceoverLang}
                onValueChange={(value) => {
                  if (value) setVoiceoverLang(value);
                }}
                disabled={busy}
              >
                <SelectTrigger
                  aria-label={t('motionBrief.voiceoverLanguage')}
                  className={SETTING_FIELD}
                >
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {VOICEOVER_LANGS.map((lang) => (
                    <SelectItem key={lang} value={lang}>
                      {t(`motionBrief.voiceover_${lang}`)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </SettingRow>

            <SettingRow wide icon={TypeIcon} label={t('motionBrief.captions')}>
              <Switch
                aria-label={t('motionBrief.captions')}
                checked={captionsEnabled}
                onCheckedChange={setCaptionsEnabled}
                disabled={busy}
              />
            </SettingRow>

            <div className="space-y-1 pt-1">
              <span className="text-[11px] font-medium text-muted-foreground">
                {t('motionBrief.negativePrompt')}
              </span>
              <Input
                aria-label={t('motionBrief.negativePromptPlaceholder')}
                className={SETTING_FIELD}
                value={negativePrompt}
                onChange={(event) => setNegativePrompt(event.target.value)}
                placeholder={t('motionBrief.negativePromptPlaceholder')}
                disabled={busy}
              />
            </div>

            <div className="flex items-center justify-between gap-2 pt-1">
              <span className="text-[11px] font-medium text-muted-foreground">
                {t('motionBrief.referenceImage')}
              </span>
              <div className="flex items-center gap-1">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  className="h-6 gap-1 px-2 text-[11px]"
                  disabled={busy}
                  onClick={() => fileInputRef.current?.click()}
                >
                  <ImagePlusIcon className="size-3" />
                  {referenceImage
                    ? t('motionBrief.changeImage')
                    : t('motionBrief.uploadImage')}
                </Button>
                {referenceImage && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon-sm"
                    className="size-6"
                    aria-label={t('common.remove')}
                    onClick={() => setReferenceImage(null)}
                  >
                    <XIcon className="size-3" />
                  </Button>
                )}
              </div>
            </div>
          </SettingsSection>
        </SecondarySidebar>

        <main className="flex h-full min-h-0 min-w-0 flex-1 flex-col overflow-y-auto">
          <div className="mx-auto flex w-full max-w-[112rem] flex-[1_0_auto] flex-col gap-4 px-6 py-5">
            {/* Workspace top row matching Animate's Script (i) + action icons */}
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
              <div className="min-w-0 grow basis-64">
                <h2 className="flex items-center gap-2 text-sm font-medium">
                  <FilmIcon className="size-4 text-muted-foreground" />
                  {t('motionBrief.promptWorkspace')}
                  {status && (
                    <InfoTip
                      text={t('animationGeneration.providerNotice', {
                        provider: status.provider.name,
                      })}
                    />
                  )}
                </h2>
              </div>
              <div className="flex min-w-0 flex-wrap items-center gap-1">
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  title={t('motionBrief.uploadImage')}
                  aria-label={t('motionBrief.uploadImage')}
                  disabled={busy}
                  onClick={() => fileInputRef.current?.click()}
                >
                  <ImagePlusIcon className="size-4" />
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  title={t('stories.clearScript')}
                  aria-label={t('stories.clearScript')}
                  disabled={busy || !prompt.trim()}
                  onClick={() => setPrompt('')}
                >
                  <Trash2Icon className="size-4" />
                </Button>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/*"
                  className="hidden"
                  onChange={(event) => {
                    handleReferenceImage(event.target.files?.[0]);
                    event.target.value = '';
                  }}
                />
                <Link
                  to="/settings/models/$category"
                  params={{ category: 'script_scene' }}
                  className={cn(
                    buttonVariants({ variant: 'ghost', size: 'sm' }),
                    'text-xs text-muted-foreground hover:text-foreground',
                  )}
                >
                  {t('engineSidebar.script_scene')} · {t('modelSettings.models')}
                </Link>
              </div>
            </div>

            {/* Collapsible top bar matching "Add lines from text" */}
            <details className="group/bar rounded-xl border border-border/50 bg-card/30">
              <summary className="flex cursor-pointer list-none items-center gap-3 px-4 py-3 outline-none transition-colors hover:bg-card/50 [&::-webkit-details-marker]:hidden">
                <ChevronRightIcon className="size-4 shrink-0 text-muted-foreground transition-transform group-open/bar:rotate-90" />
                <div className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-muted/50 text-muted-foreground">
                  <SparklesIcon className="size-4" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="text-sm font-medium text-foreground">
                    {t('motionBrief.starterPresets')}
                  </div>
                  <div className="truncate text-xs text-muted-foreground">
                    {t('animationGeneration.templateNote')}
                  </div>
                </div>
              </summary>
              <div className="flex flex-wrap items-center gap-2 border-t border-border/40 px-4 py-3 text-xs text-muted-foreground">
                <span>{t('motionBrief.selectedModelInfo')}:</span>
                <span className="font-medium text-foreground">{selectedModelLabel}</span>
                <span>·</span>
                <span>{selectedStyle?.name || t('motionBrief.animationStyle')}</span>
              </div>
            </details>

            {/* Alerts when engine/renderer is unavailable */}
            {error && (
              <div role="alert" className="rounded-xl border border-destructive/40 bg-destructive/10 px-4 py-2.5 text-sm text-destructive">
                {t('common.error')}
              </div>
            )}
            {rendererUnavailable && (
              <div role="alert" className="rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-2.5 text-sm text-amber-200">
                {status.renderer.reason || t('animationGeneration.rendererUnavailable')}
              </div>
            )}
            {localProviderMissing && (
              <div role="status" className="rounded-xl border border-border/50 bg-card/30 px-4 py-2.5 text-xs text-muted-foreground">
                {selectedProvider?.reason || status?.provider.reason || t('animationGeneration.plannerFallback')}
              </div>
            )}

            {/* Main workspace card matching Animate's rounded-xl bordered center box */}
            <div className="flex min-h-[22rem] flex-1 flex-col justify-between gap-4 rounded-xl border border-border/50 bg-card/30 p-5">
              {videoUrl && (
                <div className="space-y-3 border-b border-border/40 pb-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                    <span className="font-medium text-foreground">
                      {videoTitle.trim() || t('motionBrief.previewHeading')}
                    </span>
                    <span>
                      {selectedModelLabel} · {resolution} · {aspectRatio} ·{' '}
                      {videoDuration ? `${videoDuration.toFixed(1)}s` : `${durationSec}s`}
                    </span>
                  </div>
                  <video
                    ref={videoRef}
                    src={videoUrl}
                    controls
                    onPlay={() => setIsPlaying(true)}
                    onPause={() => setIsPlaying(false)}
                    onEnded={() => setIsPlaying(false)}
                    className="max-h-[42vh] w-full rounded-lg bg-black"
                  />
                  <div className="flex flex-wrap items-center gap-2">
                    <Button type="button" variant="outline" size="sm" onClick={togglePlayPause}>
                      {isPlaying ? <PauseIcon className="size-3.5" /> : <PlayIcon className="size-3.5" />}
                      {isPlaying ? t('common.pause') : t('common.play')}
                    </Button>
                    <a
                      href={videoUrl}
                      download
                      className={cn(buttonVariants({ variant: 'outline', size: 'sm' }), 'gap-1.5')}
                    >
                      <DownloadIcon className="size-3.5" />
                      {t('motionBrief.downloadMp4')}
                    </a>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={busy || !canGenerate}
                      onClick={() => void handleGenerate()}
                    >
                      <RefreshCwIcon className="size-3.5" />
                      {t('motionBrief.regenerate')}
                    </Button>
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      disabled={savingProject}
                      onClick={() => void handleSaveToProjects()}
                    >
                      <BookmarkPlusIcon className="size-3.5" />
                      {t('motionBrief.saveToProjects')}
                    </Button>
                  </div>
                </div>
              )}

              <div className="flex flex-1 flex-col gap-3">
                <Textarea
                  aria-label={t('clone.prompt')}
                  value={prompt}
                  onChange={(event) => setPrompt(event.target.value)}
                  placeholder={t('motionBrief.promptPlaceholder')}
                  rows={8}
                  disabled={busy}
                  className="min-h-48 flex-1 resize-none border-0 bg-transparent p-0 text-base leading-7 shadow-none focus-visible:ring-0"
                />

                {referenceImage && (
                  <div className="flex items-center gap-2 text-xs text-muted-foreground">
                    <img
                      src={referenceImage}
                      alt={t('motionBrief.referenceImage')}
                      className="size-10 rounded-md border object-cover"
                    />
                    <span>{t('motionBrief.referenceImage')}</span>
                    <button
                      type="button"
                      className="text-muted-foreground hover:text-foreground"
                      onClick={() => setReferenceImage(null)}
                    >
                      <XIcon className="size-3.5" />
                    </button>
                  </div>
                )}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border/40 pt-3">
                <div className="flex flex-wrap items-center gap-1.5">
                  {STARTER_PROMPTS.map((starter) => (
                    <Button
                      key={starter.styleId}
                      type="button"
                      variant="secondary"
                      size="sm"
                      className="h-7 text-xs"
                      disabled={busy}
                      onClick={() => {
                        setPrompt(starter.prompt);
                        const matchingStyle = styles.find(
                          (s) => s.id === starter.styleId && s.supported,
                        );
                        if (matchingStyle) setSelectedStyleId(matchingStyle.id);
                      }}
                    >
                      <SparklesIcon className="size-3" />
                      {starter.label}
                    </Button>
                  ))}
                </div>
                <span className="text-xs text-muted-foreground">{selectedModelLabel}</span>
              </div>
            </div>

            {/* Collapsible bottom section matching "> Stems" */}
            <details className="group/stems border-t border-border/40 pt-3">
              <summary className="flex cursor-pointer list-none items-center gap-1.5 text-xs font-medium text-muted-foreground outline-none hover:text-foreground [&::-webkit-details-marker]:hidden">
                <ChevronRightIcon className="size-3.5 transition-transform group-open/stems:rotate-90" />
                {t('animationGeneration.storyboardTitle')}
                {storyboard.length > 0 && (
                  <span className="ml-1 tabular-nums">({storyboard.length})</span>
                )}
              </summary>
              <div className="mt-3 space-y-2">
                {storyboard.length === 0 ? (
                  <p className="text-xs text-muted-foreground">
                    {t('motionBrief.storyboardEmpty')}
                  </p>
                ) : (
                  <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                    {storyboard.map((beat, index) => (
                      <div key={index} className="studio-panel space-y-1 p-3 text-xs">
                        <div className="font-medium text-foreground">{beat.title}</div>
                        <div className="text-muted-foreground">{beat.visual}</div>
                        <div className="text-[11px] italic text-muted-foreground">
                          {beat.caption}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </details>

            {/* Bottom status bar matching Animate's stats footer */}
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
              <span>
                {selectedModelLabel} · {resolution} · {aspectRatio} · {durationSec}s · {fps} FPS
              </span>
              <span>
                {status
                  ? t('animationGeneration.providerNotice', { provider: status.provider.name })
                  : ''}
              </span>
            </div>

            {sidebarCollapsed && (
              <div className="sticky bottom-0 z-10 mt-auto rounded-2xl border border-border/70 bg-background/75 p-3.5 shadow-lg backdrop-blur-lg">
                {generateFooter}
              </div>
            )}
          </div>
        </main>
      </div>
    </div>
  );
}
