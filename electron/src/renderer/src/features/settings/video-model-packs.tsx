import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  AlertTriangleIcon,
  CheckIcon,
  DownloadIcon,
  FilmIcon,
  HardDriveIcon,
  InfoIcon,
  LoaderCircleIcon,
  Trash2Icon,
  XIcon,
} from 'lucide-react';
import { toast } from 'sonner';
import { apiJson, describeError } from '@/lib/api/client';
import { Button } from '@/components/ui/button';
import { InstallProgress } from '@/components/model-install-progress';
import { describeInstallGroup } from '@/lib/model-install-state';
import { TERMINAL_MODEL_INSTALL_STATES, useModelInstallJobs } from '@/hooks/use-model-install-sync';
import { performanceTiers, type PerformanceTier } from '@/hooks/use-performance-profile';
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group';
import { SettingsSection } from './settings-layout';
import { ModelBrandMark } from './model-list/model-brand';
import { fmtGb } from '@shared/components/settings/models/format';
import { modelDiskShortfall } from './model-disk-space';
import { useModelCatalogue } from './model-catalogue-query';

export interface VideoPackModel {
  id: string;
  name: string;
  description: string;
  category: string;
  profiles: PerformanceTier[];
  download_url: string;
  file_size_gb: number;
  installed_size_gb: number;
  required_vram_gb: number;
  required_ram_gb: number;
  cuda_compatible: boolean;
  supports_text_to_video: boolean;
  format: string;
  license: string;
  quant?: string;
  installed: boolean;
  installation_status: 'installed' | 'not_installed';
  compatible: boolean;
  compatibility_reason: string | null;
}

export interface VideoPackState {
  hardware: {
    os: string;
    arch: string;
    is_windows_x64: boolean;
    nvidia_gpu: boolean;
    cuda_available: boolean;
    gpu_model: string | null;
    vram_total_gb: number | null;
    vram_free_gb: number | null;
    ram_total_gb: number | null;
    ram_free_gb: number | null;
    disk_free_gb: number | null;
    device_label: string;
  };
  tier: PerformanceTier;
  tiers: PerformanceTier[];
  active: { tier: PerformanceTier; models: string[]; quant?: string | null } | null;
  models: VideoPackModel[];
  all_models: VideoPackModel[];
  summary: {
    selected_count: number;
    compatible_count: number;
    installed_count: number;
    total_installed_gb: number;
    total_download_gb: number;
    available_disk_gb: number | null;
  };
}

/** Video for Windows x64 + CUDA model-pack section under Settings -> Models. */
export function VideoModelPacks() {
  const { t } = useTranslation();
  const client = useQueryClient();
  const catalogue = useModelCatalogue();
  const jobs = useModelInstallJobs();
  const [selectedTier, setSelectedTier] = useState<PerformanceTier>('balanced');
  const [starting, setStarting] = useState(false);

  const packQuery = useQuery({
    queryKey: ['video-pack', selectedTier],
    queryFn: () => apiJson<VideoPackState>(`/setup/video-pack?tier=${encodeURIComponent(selectedTier)}`),
    staleTime: 30_000,
  });

  const data = packQuery.data;
  const packModels = data?.models ?? [];
  const packIds = new Set(packModels.map((model) => model.id));
  const activeJobs =
    jobs.data?.jobs.filter(
      (job) => packIds.has(job.repo_id) && !TERMINAL_MODEL_INSTALL_STATES.has(job.state),
    ) ?? [];
  const packView = describeInstallGroup(activeJobs);
  const missingCompatible = packModels.filter((model) => model.compatible && !model.installed);
  const compatibleCount = packModels.filter((model) => model.compatible).length;
  const diskShortfall =
    missingCompatible.length > 0 && data
      ? modelDiskShortfall(
        data.summary.total_download_gb,
        data.summary.available_disk_gb,
        catalogue.data?.disk_headroom_gb,
      )
      : null;
  const lowDisk = diskShortfall !== null;
  const busy = starting || activeJobs.length > 0;

  const refresh = () =>
    Promise.all([
      packQuery.refetch(),
      client.invalidateQueries({ queryKey: ['model-install-jobs'] }),
      client.invalidateQueries({ queryKey: ['model-catalogue'] }),
      client.invalidateQueries({ queryKey: ['animation-status'] }),
    ]);

  const useVideoPack = async () => {
    if (!data || lowDisk || compatibleCount === 0) return;
    setStarting(true);
    try {
      if (missingCompatible.length > 0) {
        const results = await Promise.allSettled(
          missingCompatible.map((model) =>
            apiJson('/models/install', {
              method: 'POST',
              body: JSON.stringify({ repo_id: model.id }),
            }),
          ),
        );
        const failed = results.find((result) => result.status === 'rejected');
        const started = results.filter((result) => result.status === 'fulfilled').length;
        if (started > 0) toast.success(t('models.started_downloading', { count: started }));
        if (failed?.status === 'rejected') toast.error(describeError(failed.reason));
      }
      await apiJson('/setup/video-pack/activate', {
        method: 'POST',
        body: JSON.stringify({
          tier: selectedTier,
          models: packModels.filter((model) => model.compatible).map((model) => model.id),
        }),
      });
      if (missingCompatible.length === 0) {
        toast.success(t('models.pack_ready', { tier: t('performanceProfile.' + selectedTier) }));
      }
      await refresh();
    } catch (error) {
      toast.error(t('models.install_failed', { message: describeError(error) }));
    } finally {
      setStarting(false);
    }
  };

  const cancelDownload = async (repoId: string) => {
    try {
      await apiJson('/models/install/cancel', {
        method: 'POST',
        body: JSON.stringify({ repo_id: repoId }),
      });
      await refresh();
    } catch (error) {
      toast.error(describeError(error));
    }
  };

  const removeModel = async (repoId: string) => {
    try {
      await apiJson(`/models/${encodeURIComponent(repoId)}`, { method: 'DELETE' });
      await refresh();
    } catch (error) {
      toast.error(describeError(error));
    }
  };

  if (packQuery.isError) {
    return (
      <div role="status" className="space-y-3 p-4">
        <p>{t('common.error')}</p>
        <Button variant="outline" onClick={() => void packQuery.refetch()}>
          {t('common.retry')}
        </Button>
      </div>
    );
  }
  if (!data?.hardware || !data?.summary) return null;

  const hwSummaryParts = [
    data.hardware.gpu_model,
    data.hardware.vram_total_gb != null ? `${data.hardware.vram_total_gb.toFixed(1)} GB VRAM` : null,
    data.hardware.ram_total_gb != null ? `${data.hardware.ram_total_gb.toFixed(1)} GB RAM` : null,
  ].filter(Boolean);

  return (
    <SettingsSection
      collapsible={!packView && !lowDisk}
      defaultOpen
      icon={FilmIcon}
      title={t('models.pack_video_for', { device: data.hardware.device_label })}
    >
      <div className="space-y-2.5 p-3">
        <div className="flex min-w-0 flex-wrap items-start justify-between gap-3">
          <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-1.5">
            <p className="text-sm font-medium">
              {t('models.pack_video_for', { device: data.hardware.device_label })}
            </p>
            <details className="contents">
              <summary
                aria-label={t('common.more_info')}
                className="grid size-6 cursor-pointer list-none place-items-center rounded-full text-muted-foreground hover:bg-muted focus-visible:outline-ring [&::-webkit-details-marker]:hidden"
              >
                <InfoIcon className="size-3.5" />
              </summary>
              <p className="w-full max-w-prose py-1 text-xs leading-5 text-muted-foreground">
                {t('models.video_pack_desc')}
              </p>
            </details>
          </div>
          <span className="inline-flex items-center gap-1.5 text-xs tabular-nums text-muted-foreground">
            <HardDriveIcon className="size-3.5" aria-hidden="true" />
            {t('models.pack_download', { size: data.summary.total_download_gb.toFixed(1) })}
          </span>
        </div>

        <ToggleGroup
          aria-label={t('models.pack_video_for', { device: data.hardware.device_label })}
          value={[selectedTier]}
          onValueChange={(values) => {
            const next = performanceTiers.find((candidate) => candidate === values[0]);
            if (next) setSelectedTier(next);
          }}
          disabled={busy}
          className="grid w-full grid-cols-2 rounded-xl border border-border/60 bg-muted/45 p-1 sm:grid-cols-4"
        >
          {performanceTiers.map((candidate) => (
            <ToggleGroupItem key={candidate} value={candidate}>
              {t('performanceProfile.' + candidate)}
            </ToggleGroupItem>
          ))}
        </ToggleGroup>

        <div className="grid gap-x-5 @xl:grid-cols-2">
          {packModels.map((model) => {
            const active = activeJobs.some((job) => job.repo_id === model.id);
            return (
              <div
                key={model.id}
                className="flex min-w-0 items-center gap-2.5 border-b border-border/40 px-1 py-2"
              >
                <ModelBrandMark id={model.id} />
                <span className="min-w-0 flex-1">
                  <span
                    className="line-clamp-2 text-xs font-medium [overflow-wrap:anywhere]"
                    title={model.description}
                  >
                    {model.name}
                  </span>
                  <span className="block text-[11px] text-muted-foreground">
                    {t(
                      model.installed ? 'modelMaintenance.installed' : 'modelMaintenance.download',
                    )}{' '}
                    · {fmtGb(model.file_size_gb)} · {model.format.toUpperCase()} · {model.license}
                  </span>
                  {!model.compatible && model.compatibility_reason && (
                    <span className="mt-0.5 flex items-center gap-1 text-[11px] text-warning-foreground">
                      <AlertTriangleIcon className="size-3 shrink-0" aria-hidden="true" />
                      {model.compatibility_reason}
                    </span>
                  )}
                </span>
                {active ? (
                  <Button
                    size="icon-xs"
                    variant="ghost"
                    aria-label={t('common.cancel')}
                    onClick={() => void cancelDownload(model.id)}
                  >
                    <XIcon className="size-3.5" />
                  </Button>
                ) : model.installed ? (
                  <div className="flex shrink-0 items-center gap-1">
                    <CheckIcon className="size-3.5 text-primary" aria-hidden="true" />
                    <Button
                      size="icon-xs"
                      variant="ghost"
                      aria-label={t('common.delete')}
                      onClick={() => void removeModel(model.id)}
                    >
                      <Trash2Icon className="size-3.5 text-muted-foreground" />
                    </Button>
                  </div>
                ) : (
                  <span
                    className={`size-2 shrink-0 rounded-full border ${model.compatible ? 'border-muted-foreground/60' : 'border-warning-foreground/60'
                      }`}
                  />
                )}
              </div>
            );
          })}
        </div>

        {packView && (
          <InstallProgress
            view={packView}
            name={t('models.pack_installing', { count: activeJobs.length })}
          />
        )}

        {diskShortfall && (
          <p role="alert" className="flex items-start gap-2 text-xs text-warning-foreground">
            <AlertTriangleIcon className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
            {t('models.pack_low_disk', { ...diskShortfall })}
          </p>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border/45 pt-3">
          <p className="text-xs text-muted-foreground">
            {t('models.video_pack_summary', {
              selected: data.summary.selected_count,
              installed: data.summary.installed_count,
              installedSize: data.summary.total_installed_gb.toFixed(1),
              downloadSize: data.summary.total_download_gb.toFixed(1),
              freeSize:
                data.summary.available_disk_gb != null
                  ? data.summary.available_disk_gb.toFixed(1)
                  : '—',
            })}
          </p>
          <Button
            disabled={busy || lowDisk || compatibleCount === 0}
            onClick={() => void useVideoPack()}
          >
            {busy ? (
              <LoaderCircleIcon className="animate-spin" />
            ) : missingCompatible.length > 0 ? (
              <DownloadIcon />
            ) : (
              <CheckIcon />
            )}
            {t('models.video_pack_use')}
          </Button>
        </div>
      </div>
    </SettingsSection>
  );
}
