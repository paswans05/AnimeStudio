import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, expect, it, vi } from 'vitest';

const mock = vi.hoisted(() => ({ api: vi.fn() }));
vi.mock('@/lib/api/client', () => ({ apiJson: mock.api, describeError: String }));
vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string, opts?: Record<string, unknown>) =>
      key === 'models.pack_video_for' && opts?.device
        ? `Video for ${String(opts.device)}`
        : key,
  }),
}));
vi.mock('@/hooks/use-backend-status', () => ({ useBackendStatus: () => ({ stage: 'ready' }) }));

import { VideoModelPacks } from './video-model-packs';

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

function mockPackState(tier: string, installed = false) {
  const modelsByTier: Record<string, unknown[]> = {
    fast: [
      {
        id: 'Qwen/Qwen2.5-1.5B-Instruct',
        name: 'Qwen2.5 1.5B Instruct (Script & Scene Planner)',
        description: 'Lightweight local planner.',
        category: 'script_scene',
        profiles: ['fast', 'max'],
        download_url: 'https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct',
        file_size_gb: 3.1,
        installed_size_gb: installed ? 3.1 : 0,
        required_vram_gb: 2.0,
        required_ram_gb: 4.0,
        cuda_compatible: true,
        supports_text_to_video: true,
        format: 'safetensors',
        license: 'Apache-2.0',
        installed,
        installation_status: installed ? 'installed' : 'not_installed',
        compatible: true,
        compatibility_reason: null,
      },
    ],
    balanced: [
      {
        id: 'samuelchristlie/Wan2.1-T2V-1.3B-GGUF:Q4_K_M',
        name: 'Wan 2.1 1.3B GGUF (Q4_K_M, 480p)',
        description: '4-bit quantized 480p text-to-video diffusion.',
        category: 'video',
        profiles: ['balanced'],
        download_url: 'https://huggingface.co/samuelchristlie/Wan2.1-T2V-1.3B-GGUF',
        file_size_gb: 7.42,
        installed_size_gb: installed ? 7.42 : 0,
        required_vram_gb: 4.0,
        required_ram_gb: 8.0,
        cuda_compatible: true,
        supports_text_to_video: true,
        format: 'gguf',
        license: 'Apache-2.0',
        quant: 'Q4_K_M',
        installed,
        installation_status: installed ? 'installed' : 'not_installed',
        compatible: true,
        compatibility_reason: null,
      },
    ],
    quality: [
      {
        id: 'samuelchristlie/Wan2.1-T2V-1.3B-GGUF:Q5_K_M',
        name: 'Wan 2.1 1.3B GGUF (Q5_K_M, 480p)',
        description: '5-bit quantized 480p text-to-video diffusion.',
        category: 'video',
        profiles: ['quality', 'max'],
        download_url: 'https://huggingface.co/samuelchristlie/Wan2.1-T2V-1.3B-GGUF',
        file_size_gb: 7.62,
        installed_size_gb: 0,
        required_vram_gb: 6.0,
        required_ram_gb: 12.0,
        cuda_compatible: true,
        supports_text_to_video: true,
        format: 'gguf',
        license: 'Apache-2.0',
        quant: 'Q5_K_M',
        installed: false,
        installation_status: 'not_installed',
        compatible: false,
        compatibility_reason: 'Requires 6.0 GB VRAM (4.0 GB detected).',
      },
    ],
  };
  const models = modelsByTier[tier] ?? modelsByTier.balanced;
  return {
    hardware: {
      os: 'win32',
      arch: 'AMD64',
      is_windows_x64: true,
      nvidia_gpu: true,
      cuda_available: true,
      gpu_model: 'NVIDIA GeForce RTX 3050',
      vram_total_gb: 4.0,
      vram_free_gb: 3.8,
      ram_total_gb: 8.0,
      ram_free_gb: 4.5,
      disk_free_gb: 100.0,
      device_label: 'Windows x64 + CUDA',
    },
    tier,
    tiers: ['fast', 'balanced', 'quality', 'max'],
    active: null,
    models,
    all_models: models,
    summary: {
      selected_count: models.length,
      compatible_count: tier === 'quality' ? 0 : 1,
      installed_count: installed ? 1 : 0,
      total_installed_gb: installed ? 7.42 : 0,
      total_download_gb: installed || tier === 'quality' ? 0 : 7.42,
      available_disk_gb: 100.0,
    },
  };
}

it('renders Video for Windows x64 + CUDA, switches profiles, shows incompatibility, and activates pack', async () => {
  mock.api.mockImplementation(async (path: string) => {
    if (path.startsWith('/setup/video-pack?tier=')) {
      const tier = new URLSearchParams(path.split('?')[1]).get('tier') ?? 'balanced';
      return mockPackState(tier);
    }
    if (path === '/models') return { disk_free_gb: 100, disk_headroom_gb: 2, models: [] };
    if (path === '/models/install/status') return { jobs: [] };
    return {};
  });

  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <VideoModelPacks />
    </QueryClientProvider>,
  );

  expect(
    await screen.findByRole('heading', { name: 'Video for Windows x64 + CUDA' }),
  ).toBeInTheDocument();
  expect(screen.getByText('Wan 2.1 1.3B GGUF (Q4_K_M, 480p)')).toBeInTheDocument();

  // Switch to Quality -> incompatible on 4 GB VRAM / 8 GB RAM
  fireEvent.click(screen.getByText('performanceProfile.quality').closest('button')!);
  expect(await screen.findByText('Requires 6.0 GB VRAM (4.0 GB detected).')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'models.video_pack_use' })).toBeDisabled();

  // Switch back to Balanced and click Use Video Pack
  fireEvent.click(screen.getByText('performanceProfile.balanced').closest('button')!);
  const useBtn = await screen.findByRole('button', { name: 'models.video_pack_use' });
  await waitFor(() => expect(useBtn).toBeEnabled());
  fireEvent.click(useBtn);

  await waitFor(() =>
    expect(mock.api).toHaveBeenCalledWith('/models/install', {
      method: 'POST',
      body: JSON.stringify({ repo_id: 'samuelchristlie/Wan2.1-T2V-1.3B-GGUF:Q4_K_M' }),
    }),
  );
  await waitFor(() =>
    expect(mock.api).toHaveBeenCalledWith('/setup/video-pack/activate', {
      method: 'POST',
      body: JSON.stringify({
        tier: 'balanced',
        models: ['samuelchristlie/Wan2.1-T2V-1.3B-GGUF:Q4_K_M'],
      }),
    }),
  );
});
