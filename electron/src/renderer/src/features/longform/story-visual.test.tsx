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
  deleteAnimationJob: vi.fn(),
}));

vi.mock('@/lib/api/animation', () => ({
  ...animationMocks,
  animationVideoUrl: (path: string) => `http://localhost:17493${path}`,
}));

import { StoryBlock } from './story-block';
import { StoryInspector } from './story-inspector';
import { StoryTimeline } from './story-timeline';
import { cleanupVisualCache } from './story-visual';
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
        duration: undefined,
      },
    }),
  );
});

it('synchronizes prompt and target_duration with the narrator clip duration', async () => {
  const draft = makeDraft();
  draft.lines[1] = {
    ...draft.lines[1],
    visual: {
      styleId: 'kurzgesagt',
      prompt: 'Cosmic dust swirling into a bright star.',
      jobId: null,
      videoUrl: null,
    },
  };
  const onUpdate = vi.fn();
  animationMocks.generateAnimation.mockResolvedValue('animation_job_sync');
  animationMocks.streamAnimationJob.mockImplementation(async (_jobId, onEvent) => {
    onEvent({
      type: 'done',
      duration: 4.5,
      video_url: '/animation/jobs/animation_job_sync/video',
    });
  });

  render(
    <StoryInspector
      draft={draft}
      profiles={profiles}
      line={draft.lines[1]}
      clips={[{ id: 'l1', character: 'n1', start: 0, end: 4.5 }]}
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
    expect(animationMocks.generateAnimation).toHaveBeenCalledWith({
      style_id: 'kurzgesagt',
      prompt: expect.stringContaining('Synchronize with Narrator speech (~4.5s): "The stars awakened."'),
      confirmed_provider_id: 'local',
      target_duration: 4.5,
    }),
  );
  await waitFor(() =>
    expect(onUpdate).toHaveBeenCalledWith({
      visual: {
        styleId: 'kurzgesagt',
        prompt: 'Cosmic dust swirling into a bright star.',
        jobId: 'animation_job_sync',
        videoUrl: '/animation/jobs/animation_job_sync/video',
        duration: 4.5,
      },
    }),
  );
});

it('displays the animated video alongside the narrator line in StoryBlock', () => {
  const draft = makeDraft();
  draft.lines[1] = {
    ...draft.lines[1],
    visual: {
      styleId: 'kurzgesagt',
      prompt: 'Cosmic dust swirling into a bright star.',
      jobId: 'animation_job_sync',
      videoUrl: '/animation/jobs/animation_job_sync/video',
      duration: 4.5,
    },
  };

  const { container } = render(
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
      onUpdate={vi.fn()}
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

  const inlineVideo = container.querySelector('[data-slot="line-visual-video"]') as HTMLVideoElement;
  expect(inlineVideo).not.toBeNull();
  expect(inlineVideo.getAttribute('src')).toBe(
    'http://localhost:17493/animation/jobs/animation_job_sync/video',
  );
});

it('renders the Play button on the left of Visual and shows inline animation progress', () => {
  const draft = makeDraft();
  const onPreview = vi.fn();
  const { container } = render(
    <StoryBlock
      count={draft.lines.length}
      draft={draft}
      profiles={profiles}
      disabled={false}
      canMerge={false}
      canPreview={true}
      previewing={false}
      previewUrl={null}
      visualProgress={{ percent: 55, detail: 'Rendering frame 50/100' }}
      inputRef={() => {}}
      onUpdate={vi.fn()}
      onPreview={onPreview}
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

  const playSlot = container.querySelector('[data-slot="line-visual-play"]') as HTMLElement;
  expect(playSlot).not.toBeNull();
  const playButton = within(playSlot).getByRole('button', { name: i18n.t('stories.preview') });
  fireEvent.click(playButton);
  expect(onPreview).toHaveBeenCalledTimes(1);

  expect(screen.getByText('Rendering frame 50/100')).toBeInTheDocument();
  expect(screen.getByText('55%')).toBeInTheDocument();
  expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '55');
});

it('displays the visual track and video stage separately on StoryTimeline', () => {
  const draft = makeDraft();
  draft.lines[1] = {
    ...draft.lines[1],
    visual: {
      styleId: 'kurzgesagt',
      prompt: 'Cosmic dust swirling into a bright star.',
      jobId: 'animation_job_sync',
      videoUrl: '/animation/jobs/animation_job_sync/video',
      duration: 4.5,
    },
  };

  const { container } = render(<StoryTimeline draft={draft} src={null} />);

  const videoPanel = container.querySelector('[data-slot="timeline-video-panel"]');
  const videoTrack = container.querySelector('[data-slot="timeline-video-track"]');
  const stageVideo = container.querySelector('[data-slot="timeline-video-stage"]') as HTMLVideoElement;
  expect(videoPanel).not.toBeNull();
  expect(videoTrack).not.toBeNull();
  expect(stageVideo).not.toBeNull();
  expect(stageVideo.getAttribute('src')).toBe(
    'http://localhost:17493/animation/jobs/animation_job_sync/video',
  );
  expect(screen.getByText(i18n.t('stories.visual'))).toBeInTheDocument();
});

it('cleans up unique animation job caches when a project or script is removed', async () => {
  animationMocks.deleteAnimationJob.mockResolvedValue(undefined);
  await cleanupVisualCache([
    {
      id: 'l1',
      text: 'Line 1',
      profileId: null,
      visual: { styleId: 'kurzgesagt', prompt: 'p1', jobId: 'animation_job_1', videoUrl: '/v1' },
    },
    {
      id: 'l2',
      text: 'Line 2',
      profileId: null,
      visual: { styleId: 'kurzgesagt', prompt: 'p2', jobId: 'animation_job_1', videoUrl: '/v1' },
    },
    {
      id: 'l3',
      text: 'Line 3',
      profileId: null,
      visual: { styleId: 'vox', prompt: 'p3', jobId: 'animation_job_2', videoUrl: '/v2' },
    },
  ]);

  expect(animationMocks.deleteAnimationJob).toHaveBeenCalledTimes(2);
  expect(animationMocks.deleteAnimationJob).toHaveBeenCalledWith('animation_job_1');
  expect(animationMocks.deleteAnimationJob).toHaveBeenCalledWith('animation_job_2');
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
