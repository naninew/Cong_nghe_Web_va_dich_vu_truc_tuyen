import type { DeckTree } from '../types';
import type { SelectOption } from '../components/common/AppSelect.vue';

export function buildDeckSelectOptions(
  decks: DeckTree[],
  includeAllOption?: { label: string }
): SelectOption[] {
  const out: SelectOption[] = [];
  if (includeAllOption) {
    out.push({ value: null, label: includeAllOption.label, fullLabel: includeAllOption.label });
  }

  const walk = (nodes: DeckTree[], depth = 0, prefix = '') => {
    for (const node of nodes) {
      const shortName = node.name.split('::').pop() || node.name;
      const fullLabel = prefix ? `${prefix} › ${shortName}` : shortName;
      const countText = `${node.total_cards.toLocaleString()} thẻ`;
      out.push({
        value: node.id,
        label: shortName,
        fullLabel: `${fullLabel} (${countText})`,
        badge: countText,
        depth,
      });
      if (node.children?.length) {
        walk(node.children, depth + 1, fullLabel);
      }
    }
  };

  walk(decks);
  return out;
}
