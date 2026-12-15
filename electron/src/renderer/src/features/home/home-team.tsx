import type { MouseEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { GlobeIcon } from 'lucide-react';
import { GitHubIcon, XLogoIcon } from '@/components/brand-icons';
import { getBridge } from '@/components/bridge';
import { runRendererTask } from '@/lib/global-error-recovery';

const team = [
  {
    name: 'homeUi.teamSanjay',
    role: 'homeUi.creatorCoreTeam',
    initials: 'SP',
    links: [
      { kind: 'website', handle: 'paswans.dev', href: 'https://paswans05.dev' },
      { kind: 'github', handle: '@paswans05', href: 'https://github.com/paswans05' },
      { kind: 'x', handle: '@unofficialsanju', href: 'https://x.com/unofficialsanju' },
    ],
  },
  {
    name: 'homeUi.teamMukul',
    role: 'homeUi.coreTeam',
    initials: 'MS',
    links: [
      { kind: 'website', handle: 'mukulsharma.dev', href: 'https://mukulsharma.dev' },
      { kind: 'github', handle: '@mukul9897', href: 'https://github.com/mukul9897' },
      { kind: 'x', handle: '@MukulSh89889732', href: 'https://x.com/MukulSh89889732' },
    ],
  },
  {
    name: 'homeUi.teamPushpendra',
    role: 'homeUi.coreTeam',
    initials: 'PR',
    links: [
      {
        kind: 'website',
        handle: 'pushpendrarathore.dev',
        href: 'https://pushpendrarathore.dev',
      },
      {
        kind: 'github',
        handle: '@ps020291-blip',
        href: 'https://github.com/ps020291-blip',
      },
      {
        kind: 'x',
        handle: '@pushpendra_1990',
        href: 'https://x.com/pushpendra_1990',
      },
    ],
  },
] as const;

function openExternal(event: MouseEvent<HTMLAnchorElement>) {
  const bridge = getBridge();
  if (!bridge) return;
  event.preventDefault();
  const href = event.currentTarget.href;
  runRendererTask('Open team profile', () => bridge.files.openExternal(href));
}

export function HomeTeam() {
  const { t, i18n } = useTranslation();
  const teamNames = new Intl.ListFormat(i18n.language, {
    style: 'long',
    type: 'conjunction',
  }).format(team.map((member) => t(member.name)));
  return (
    <section className="home-team" aria-label={teamNames}>
      <h3 className="text-sm font-medium">{teamNames}</h3>
      <ul className="home-team-list">
        {team.map((member) => (
          <li key={member.name} className="home-team-card">
            <span className="home-team-avatar" aria-hidden="true">
              {member.initials}
            </span>
            <div className="min-w-0 flex-1">
              <strong className="block truncate text-sm">{t(member.name)}</strong>
              <span className="block text-xs text-muted-foreground">{t(member.role)}</span>
              <div className="home-team-links">
                {member.links.map(({ kind, handle, href }) => {
                  const label =
                    kind === 'website' ? t('homeUi.website') : kind === 'github' ? 'GitHub' : 'X';
                  const Icon =
                    kind === 'website' ? GlobeIcon : kind === 'github' ? GitHubIcon : XLogoIcon;
                  return (
                    <a
                      key={kind}
                      href={href}
                      target="_blank"
                      rel="noopener noreferrer"
                      aria-label={`${label} ${handle}`}
                      title={`${label} ${handle}`}
                      onClick={openExternal}
                    >
                      <Icon aria-hidden="true" />
                    </a>
                  );
                })}
              </div>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
