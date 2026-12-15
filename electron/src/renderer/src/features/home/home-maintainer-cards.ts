import { WEBSITE_URL, X_URL } from '../../../../shared/utils/contactLinks.js';

/** Core team hover cards: name, role and the profiles people can follow. */
export const homeMaintainerCards: Record<
  string,
  {
    name: 'homeUi.maintainerSanjay' | 'homeUi.maintainerMukul';
    role: 'homeUi.creatorCoreTeam' | 'homeUi.coreTeam';
    links: CardLink[];
  }
> = {
  debpalash: {
    name: 'homeUi.maintainerSanjay',
    role: 'homeUi.creatorCoreTeam',
    links: [
      { kind: 'website', handle: 'paswans.dev', href: WEBSITE_URL },
      {
        kind: 'github',
        handle: '@paswans05',
        href: 'https://github.com/paswans05',
      },
      { kind: 'x', handle: '@unofficialsanju', href: X_URL },
    ],
  },
  velixio: {
    name: 'homeUi.maintainerMukul',
    role: 'homeUi.coreTeam',
    links: [
      { kind: 'website', handle: 'mukulsharma.dev', href: 'https://mukulsharma.dev' },
      {
        kind: 'github',
        handle: '@mukul9897',
        href: 'https://github.com/mukul9897',
      },
      { kind: 'x', handle: '@MukulSh89889732', href: 'https://x.com/MukulSh89889732' },
    ],
  },
};

export type CardLink = {
  kind: 'website' | 'github' | 'x';
  handle: string;
  href: string;
};
