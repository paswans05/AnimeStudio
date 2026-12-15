import avatar0 from './contributors/paswans05.jpg';
import avatar1 from './contributors/mukul9897.jpg';


// GitHub /repos/paswans05/AnimeStudio/contributors snapshot, 2026-10-25.
// Human contributors with strictly more than 10 repository commits; bundled for offline use.
// Regenerate with `uv run scripts/update_contributors.py` (weekly: .github/workflows/contributors-refresh.yml).
// Core maintainers are assigned by the project owner, independently of commit counts.
export const homeCoreMaintainers = ['paswans05', 'mukul9897'] as const;

export const homeContributors = [
  { login: 'paswans05', commits: 35, avatar: avatar0 },
  { login: 'mukul9897', commits: 7, avatar: avatar1 },
  
] as const;
