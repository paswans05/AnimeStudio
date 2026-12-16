import type { LucideIcon } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { useModelCatalogue } from '../model-catalogue-query';
import { familyIcons } from '../model-family';
import { familyModels } from './linking';
import { FamilyList } from './family-list';
import { LocalModelPath } from './local-model-path';
import { modelFamilyItem } from './model-line';
import { useModelOps } from './model-ops';

/** Local Script & Scene planner weights (Qwen2.5 1.5B Instruct) under Settings -> Models. */
export function ScriptSceneModelList({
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
    ? familyModels(catalogue.data.models, 'script_scene').map((model) =>
        modelFamilyItem({ model, ops, summary: model.repo_id }),
      )
    : undefined;

  return (
    <>
      <FamilyList
        title={title ?? t('engineSidebar.script_scene')}
        icon={icon ?? familyIcons.script_scene}
        items={items}
      />
      <div className="px-3 pb-3">
        <LocalModelPath family="script_scene" engineId="qwen2.5-1.5b-instruct" />
      </div>
      {ops.confirmDialog}
    </>
  );
}
