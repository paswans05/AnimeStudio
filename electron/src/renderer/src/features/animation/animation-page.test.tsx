import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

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

beforeEach(() => {
  api.cancelAnimationJob.mockResolvedValue(undefined);
  api.generateAnimation.mockResolvedValue('animation_123');
  api.getAnimationStatus.mockResolvedValue({
    renderer: { available: true, reason: null, browser: 'chrome' },
    provider: { id: 'openai', name: 'OpenAI', local: false, ready: true, reason: null },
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

it('discloses the configured provider and sends the prompt only after Generate is selected', async () => {
  const { container } = render(<AnimationPage />);
  expect(container.querySelector('main')).toHaveClass('h-full', 'min-h-0', 'overflow-y-auto');

  expect(await screen.findByText('animationGeneration.providerNotice:OpenAI')).toBeInTheDocument();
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
      confirmed_provider_id: 'openai',
    }),
  );
});

it('starts a template sample preview without submitting a prompt to the provider', async () => {
  render(<AnimationPage />);
  const previews = await screen.findAllByRole('button', { name: 'dub.preview' });
  fireEvent.click(previews[0]);

  await waitFor(() => expect(api.renderAnimationStylePreview).toHaveBeenCalledWith('graph'));
  expect(api.generateAnimation).not.toHaveBeenCalled();
});

it('fills the prompt and selects a matching supported style from a starter preset', async () => {
  render(<AnimationPage />);
  const starterButton = await screen.findByRole('button', { name: 'Graph Animation' });
  fireEvent.click(starterButton);

  expect(screen.getByLabelText('clone.prompt')).toHaveValue(
    'Show renewable energy adoption rising from 18% to 74% over five years.',
  );
});
