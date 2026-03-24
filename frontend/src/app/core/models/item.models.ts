export interface PageResponse<T> {
  content: T[];
  page: number;
  size: number;
  totalElements: number;
  totalPages: number;
  last: boolean;
}

export interface ItemSummary {
  itemId: number;
  name: string;
  station: string | null;
}

export interface Ingredient {
  name: string;
  quantity: number;
}

export interface Recipe {
  station: string | null;
  ingredients: Ingredient[];
}

export interface UsedInRecipe {
  result: string;
  quantity: number;
}

export interface ItemDetail {
  itemId: number;
  name: string;
  recipe: Recipe | null;
  usedInRecipes: UsedInRecipe[];
}

export interface ItemSearchFilters {
  name?: string;
  station?: string;
  page?: number;
  size?: number;
}
