import type { LucideIcon } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { useModelCatalogue } from '../model-catalogue-query';
import { familyIcons } from '../model-family';
import { familyModels } from './linking';
import { FamilyList } from './family-list';
import { modelFamilyItem } from './model-line';
import { useModelOps } from './model-ops';

/** Local video/animation diffusion weights (e.g. Wan 2.1 GGUF) under Settings -> Models -> Video. */
export function VideoModelList({
  title,
  icon,
}: {
  title?: string;
  icon?: LucideIcon;
} = {}) {
  const { t } = useTranslation();
  const catalogue = useModelCatalogue();
  const ops = useModelOps({ trackResidency: false });
  const items = catalogue.data
    ? familyModels(catalogue.data.models, 'video').map((model) =>
        modelFamilyItem({ model, ops, summary: model.repo_id }),
      )
    : undefined;

  return (
    <>
      <FamilyList
        title={title ?? t('engineSidebar.video')}
        icon={icon ?? familyIcons.video}
        items={items}
      />
      {ops.confirmDialog}
    </>
  );
}
