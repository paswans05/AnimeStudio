import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render as renderUi, screen, waitFor, within } from '@testing-library/react';
import type { ReactElement, ReactNode } from 'react';
import { beforeEach, expect, it, vi } from 'vitest';
import i18n from '@/i18n';

const animationMocks = vi.hoisted(() => ({
  listAnimationStyles: vi.fn(),
  getAnimationStatus: vi.fn(),
  generateAnimation: vi.fn(),
  renderAnimationStylePreview: vi.fn(),
  streamAnimationJob: vi.fn(),
  cancelAnimationJob: vi.fn(),
}));

vi.mock('@/lib/api/animation', () => ({
  ...animationMocks,
  animationVideoUrl: (path: string) => `http://localhost:17493${path}`,
}));

import { StoryBlock } from './story-block';
import { StoryInspector } from './story-inspector';
import { blankLongformDraft, type Draft } from './longform-session';

const profiles = [{ id: 'p1', name: 'Ava' }];

function Queries({ children }: { children: ReactNode }) {
  return <QueryClientProvider client={new QueryClient()}>{children}</QueryClientProvider>;
}
const render = (ui: ReactElement) => renderUi(ui, { wrapper: Queries });

function makeDraft(): Draft {
  const draft = blankLongformDraft();
  draft.cast = [
    { id: 'n1', name: 'Narrator', profileId: 'p1' },
    { id: 'c1', name: 'Hero', profileId: 'p1' },
  ];
  draft.lines = [
    { id: 'h1', text: '# Chapter 1', profileId: null },
    { id: 'l1', character: 'n1', text: 'The stars awakened.', profileId: null },
    { id: 'l2', character: 'c1', text: 'Let us begin.', profileId: null },
  ];
  return draft;
}

beforeEach(() => {
  vi.clearAllMocks();
  animationMocks.listAnimationStyles.mockResolvedValue([
    { id: 'kurzgesagt', name: 'Kurzgesagt Animation', aliases: [], supported: true, unavailable_reason: null },
    { id: 'vox', name: 'Vox Paper Collage', aliases: [], supported: true, unavailable_reason: null },
  ]);
  animationMocks.getAnimationStatus.mockResolvedValue({
    renderer: { available: true, reason: null, browser: 'chrome.exe' },
    provider: { id: 'local', name: 'Local', local: true, ready: true, reason: null },
  });
});

it('renders a visual trigger on every narrator/speaker line but not on chapter headings', () => {
  const draft = makeDraft();
  const baseProps = {
    count: draft.lines.length,
    draft,
    profiles,
    disabled: false,
    canMerge: false,
    canPreview: true,
    previewing: false,
    previewUrl: null,
    inputRef: () => {},
    onUpdate: vi.fn(),
    onPreview: vi.fn(),
    onStopPreview: vi.fn(),
    onInsert: vi.fn(),
    onInlineVoice: vi.fn(),
    onMove: vi.fn(),
    onRemove: vi.fn(),
    onMerge: vi.fn(),
  };

  const { container } = render(
    <>
      <StoryBlock {...baseProps} line={draft.lines[0]} index={0} />
      <StoryBlock {...baseProps} line={draft.lines[1]} index={1} />
      <StoryBlock {...baseProps} line={draft.lines[2]} index={2} />
    </>,
  );

  const blocks = Array.from(container.querySelectorAll('[data-slot="story-block"]'));
  expect(within(blocks[0] as HTMLElement).queryByRole('button', { name: i18n.t('stories.visual') })).toBeNull();
  expect(within(blocks[0] as HTMLElement).queryByRole('textbox', { name: i18n.t('stories.visualPlaceholder') })).toBeNull();
  expect(within(blocks[1] as HTMLElement).getByRole('button', { name: i18n.t('stories.visual') })).toBeInTheDocument();
  expect(within(blocks[1] as HTMLElement).getByRole('textbox', { name: i18n.t('stories.visualPlaceholder') })).toBeInTheDocument();
  expect(within(blocks[2] as HTMLElement).getByRole('button', { name: i18n.t('stories.visual') })).toBeInTheDocument();
  expect(within(blocks[2] as HTMLElement).getByRole('textbox', { name: i18n.t('stories.visualPlaceholder') })).toBeInTheDocument();
});

it('updates line.visual.prompt when typing directly in the inline visual input', () => {
  const draft = makeDraft();
  const onUpdate = vi.fn();
  render(
    <StoryBlock
      count={draft.lines.length}
      draft={draft}
      profiles={profiles}
      disabled={false}
      canMerge={false}
      canPreview={true}
      previewing={false}
      previewUrl={null}
      inputRef={() => {}}
      onUpdate={onUpdate}
      onPreview={vi.fn()}
      onStopPreview={vi.fn()}
      onInsert={vi.fn()}
      onInlineVoice={vi.fn()}
      onMove={vi.fn()}
      onRemove={vi.fn()}
      onMerge={vi.fn()}
      line={draft.lines[1]}
      index={1}
    />,
  );

  const visualInput = screen.getByRole('textbox', { name: i18n.t('stories.visualPlaceholder') });
  fireEvent.change(visualInput, { target: { value: 'Wide shot of glowing nebula' } });
  expect(onUpdate).toHaveBeenCalledWith({
    visual: {
      styleId: 'kurzgesagt',
      prompt: 'Wide shot of glowing nebula',
      jobId: null,
      videoUrl: null,
    },
  });
});

it('generates and attaches a visual to the selected line in StoryInspector', async () => {
  const draft = makeDraft();
  const onUpdate = vi.fn();
  animationMocks.generateAnimation.mockResolvedValue('animation_job_1');
  animationMocks.streamAnimationJob.mockImplementation(async (_jobId, onEvent) => {
    onEvent({
      type: 'done',
      video_url: '/animation/jobs/animation_job_1/video',
    });
  });

  render(
    <StoryInspector
      draft={draft}
      profiles={profiles}
      line={draft.lines[1]}
      clips={[]}
      disabled={false}
      canPreview={true}
      previewing={false}
      trackOf={(character) => character ?? ''}
      onUpdate={onUpdate}
      onPreview={vi.fn()}
      onStopPreview={vi.fn()}
    />,
  );

  const generateBtn = await screen.findByRole('button', { name: i18n.t('nav.animate') });
  await waitFor(() => expect(generateBtn).not.toBeDisabled());
  fireEvent.click(generateBtn);

  await waitFor(() =>
    expect(onUpdate).toHaveBeenCalledWith({
      visual: {
        styleId: 'kurzgesagt',
        prompt: 'The stars awakened.',
        jobId: 'animation_job_1',
        videoUrl: '/animation/jobs/animation_job_1/video',
      },
    }),
  );
});

it('renders the attached visual video player and allows removing it', async () => {
  const draft = makeDraft();
  draft.lines[1] = {
    ...draft.lines[1],
    visual: {
      styleId: 'vox',
      prompt: 'The stars awakened.',
      jobId: 'animation_job_2',
      videoUrl: '/animation/jobs/animation_job_2/video',
    },
  };
  const onUpdate = vi.fn();

  const { container } = render(
    <StoryInspector
      draft={draft}
      profiles={profiles}
      line={draft.lines[1]}
      clips={[]}
      disabled={false}
      canPreview={true}
      previewing={false}
      trackOf={(character) => character ?? ''}
      onUpdate={onUpdate}
      onPreview={vi.fn()}
      onStopPreview={vi.fn()}
    />,
  );

  const video = container.querySelector('[data-slot="line-visual-video"]') as HTMLVideoElement;
  expect(video).not.toBeNull();
  expect(video.getAttribute('src')).toBe('http://localhost:17493/animation/jobs/animation_job_2/video');

  fireEvent.click(screen.getByRole('button', { name: i18n.t('common.remove') }));
  expect(onUpdate).toHaveBeenCalledWith({ visual: undefined });
});
