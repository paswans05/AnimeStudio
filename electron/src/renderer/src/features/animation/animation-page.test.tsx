import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

vi.mock('@tanstack/react-router', () => ({
  useNavigate: () => vi.fn(),
  Link: ({
    to,
    params,
    children,
    className,
  }: {
    to: string;
    params?: Record<string, string>;
    children: ReactNode;
    className?: string;
  }) => {
    const href = Object.entries(params ?? {}).reduce(
      (acc, [key, value]) => acc.replace(`$${key}`, value),
      to,
    );
    return (
      <a href={href} className={className}>
        {children}
      </a>
    );
  },
}));

const api = vi.hoisted(() => ({
  cancelAnimationJob: vi.fn(),
  generateAnimation: vi.fn(),
  getAnimationStatus: vi.fn(),
  listAnimationJobs: vi.fn(),
  listAnimationStyles: vi.fn(),
  renderAnimationStylePreview: vi.fn(),
  streamAnimationJob: vi.fn(),
}));

vi.mock('@/lib/api/animation', () => ({
  animationVideoUrl: (path: string) => path,
  cancelAnimationJob: api.cancelAnimationJob,
  generateAnimation: api.generateAnimation,
  getAnimationStatus: api.getAnimationStatus,
  listAnimationJobs: api.listAnimationJobs,
  listAnimationStyles: api.listAnimationStyles,
  renderAnimationStylePreview: api.renderAnimationStylePreview,
  streamAnimationJob: api.streamAnimationJob,
}));
vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string, values?: { provider?: string }) =>
      key === 'animationGeneration.providerNotice'
        ? `${key}:${values?.provider}`
        : key,
  }),
}));

import { AnimationPage } from './animation-page';

function renderAnimationPage() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <AnimationPage />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  api.cancelAnimationJob.mockResolvedValue(undefined);
  api.generateAnimation.mockResolvedValue('animation_123');
  api.getAnimationStatus.mockResolvedValue({
    renderer: { available: true, reason: null, browser: 'chrome' },
    provider: {
      id: 'animestudio-local',
      name: 'AnimeStudio Local (Qwen2.5 1.5B)',
      local: true,
      ready: true,
      reason: null,
    },
  });
  api.listAnimationJobs.mockResolvedValue([]);
  api.listAnimationStyles.mockResolvedValue([
    { id: 'graph', name: 'Graph Animation', aliases: [], supported: true, unavailable_reason: null },
    {
      id: 'stick-figure',
      name: 'Stick Figure Animation',
      aliases: [],
      supported: false,
      unavailable_reason: 'example_specific_engine',
    },
  ]);
  api.renderAnimationStylePreview.mockResolvedValue('animation_preview');
  api.streamAnimationJob.mockResolvedValue(undefined);
});

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

it('discloses the local planner and sends the prompt only after Generate is selected', async () => {
  const { container } = renderAnimationPage();
  expect(container.querySelector('main')).toHaveClass('h-full', 'min-h-0', 'overflow-y-auto');

  expect(
    await screen.findByText('animationGeneration.providerNotice:AnimeStudio Local (Qwen2.5 1.5B)'),
  ).toBeInTheDocument();
  expect(screen.getByText('animationGeneration.templateNote')).toBeInTheDocument();
  expect(screen.getByText('animationGeneration.unavailableStyle')).toBeInTheDocument();

  fireEvent.change(screen.getByLabelText('clone.prompt'), {
    target: { value: 'A traveler crosses a quiet plain.' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'sfx.generate' }));

  await waitFor(() =>
    expect(api.generateAnimation).toHaveBeenCalledWith({
      style_id: 'graph',
      prompt: 'A traveler crosses a quiet plain.',
      confirmed_provider_id: 'animestudio-local',
    }),
  );
});

it('links to the local planner model when it has not been downloaded', async () => {
  api.getAnimationStatus.mockResolvedValue({
    renderer: { available: true, reason: null, browser: 'chrome' },
    provider: {
      id: 'animestudio-local',
      name: 'AnimeStudio Local (Qwen2.5 1.5B)',
      local: true,
      ready: false,
      reason: 'Download the local animation planner model.',
    },
  });

  renderAnimationPage();

  expect(
    await screen.findByRole('link', { name: 'engineSidebar.script_scene · modelSettings.models' }),
  ).toHaveAttribute('href', '/settings/models/script_scene');
});

it('starts a template sample preview without submitting a prompt to the provider', async () => {
  renderAnimationPage();
  const previews = await screen.findAllByRole('button', { name: 'dub.preview' });
  fireEvent.click(previews[0]);

  await waitFor(() => expect(api.renderAnimationStylePreview).toHaveBeenCalledWith('graph'));
  expect(api.generateAnimation).not.toHaveBeenCalled();
});

it('fills the prompt and selects a matching supported style from a starter preset', async () => {
  renderAnimationPage();
  const starterButton = await screen.findByRole('button', { name: 'Graph Animation' });
  fireEvent.click(starterButton);

  expect(screen.getByLabelText('clone.prompt')).toHaveValue(
    'Show renewable energy adoption rising from 18% to 74% over five years.',
  );
});

it('shows completion percentage and current stage detail while generating', async () => {
  api.streamAnimationJob.mockImplementation((_jobId, onEvent) => {
    onEvent({
      type: 'progress',
      stage: 'rendering',
      percent: 62,
      detail: 'Rendering frame 60/120',
    });
    return new Promise(() => {});
  });

  renderAnimationPage();
  await screen.findByRole('button', { name: 'Graph Animation' });

  fireEvent.change(screen.getByLabelText('clone.prompt'), {
    target: { value: 'A comet passing over a quiet valley.' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'sfx.generate' }));

  expect(await screen.findByText('Rendering frame 60/120')).toBeInTheDocument();
  expect(screen.getByText('62%')).toBeInTheDocument();
  expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '62');
});

it('sends MotionBrief sidebar settings and video pack tier when configured', async () => {
  renderAnimationPage();
  await screen.findByRole('button', { name: 'Graph Animation' });

  fireEvent.change(screen.getByLabelText('motionBrief.videoTitle'), {
    target: { value: 'Solar Flare Explainer' },
  });
  fireEvent.click(screen.getByText('performanceProfile.fast').closest('button')!);
  fireEvent.change(screen.getByLabelText('clone.prompt'), {
    target: { value: 'Solar flare erupting from the sun.' },
  });
  fireEvent.change(screen.getByLabelText('motionBrief.negativePromptPlaceholder'), {
    target: { value: 'blurry, low contrast' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'sfx.generate' }));

  await waitFor(() =>
    expect(api.generateAnimation).toHaveBeenCalledWith(
      expect.objectContaining({
        style_id: 'graph',
        prompt: 'Solar flare erupting from the sun.',
        confirmed_provider_id: 'animestudio-local',
        tier: 'fast',
        title: 'Solar Flare Explainer',
        negative_prompt: 'blurry, low contrast',
        aspect_ratio: '16:9',
        resolution: '480p',
        target_duration: 5,
        fps: 16,
      }),
    ),
  );
});
