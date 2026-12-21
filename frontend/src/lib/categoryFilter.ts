import { CATEGORY_UUID_MAP } from './constants';

export interface DiscoverCategoryOption {
  id: string;
  name: string;
  slug: string;
  icon?: string | null;
}

export type CategoryFilterResolution =
  | { status: 'all'; categoryId: undefined }
  | { status: 'waiting' }
  | { status: 'resolved'; categoryId: string }
  | { status: 'unresolved' };

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function resolveDiscoverCategoryFilter(
  selectedCategory: string,
  liveCategories: DiscoverCategoryOption[],
  categoriesLoaded: boolean
): CategoryFilterResolution {
  if (!selectedCategory || selectedCategory === 'all') {
    return { status: 'all', categoryId: undefined };
  }

  if (!categoriesLoaded && liveCategories.length === 0) {
    return { status: 'waiting' };
  }

  if (liveCategories.length > 0) {
    const normalized = selectedCategory.trim().toLowerCase();
    const firstToken = normalized.split('-')[0];

    const exact = liveCategories.find(
      (c) =>
        c.id === selectedCategory ||
        c.slug.toLowerCase() === normalized ||
        c.name.toLowerCase() === normalized
    );
    if (exact) {
      return { status: 'resolved', categoryId: exact.id };
    }

    if (firstToken.length >= 2) {
      const partial = liveCategories.find(
        (c) =>
          c.slug.toLowerCase().includes(firstToken) ||
          c.name.toLowerCase().includes(firstToken)
      );
      if (partial) {
        return { status: 'resolved', categoryId: partial.id };
      }
    }

    if (UUID_PATTERN.test(selectedCategory)) {
      return { status: 'resolved', categoryId: selectedCategory };
    }

    return { status: 'unresolved' };
  }

  const mappedUuid = CATEGORY_UUID_MAP[selectedCategory];
  if (mappedUuid) {
    return { status: 'resolved', categoryId: mappedUuid };
  }

  if (UUID_PATTERN.test(selectedCategory)) {
    return { status: 'resolved', categoryId: selectedCategory };
  }

  return { status: 'unresolved' };
}
