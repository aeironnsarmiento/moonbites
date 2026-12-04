import {
  createManualRecipeImport,
  deleteRecipeImport as deleteRecipeImportRequest,
  fetchCuisineFacets,
  fetchHighlightedRecipes,
  fetchRecipeImportById,
  fetchRecipeImports,
  patchRecipeImportMetadata,
  patchRecipeImportOverrides,
  putRecipeImportVariants,
  toggleRecipeImportFavorite,
  updateRecipeImportServings,
  updateRecipeImportTimesCooked,
} from "../services/recipeService";
import type {
  CuisineFacet,
  PaginatedRecipeImportsResponse,
  RecipeListQuery,
} from "../types/api";
import type {
  NormalizedRecipe,
  RecipeCardItem,
  RecipeImportRecord,
  UpdateRecipeMetadataPayload,
  UpdateRecipeOverridesPayload,
  UpdateRecipeVariantsPayload,
} from "../types/recipe";
import { formatDate } from "../utils/formatDate";

function isManualRecipeUrl(value: string) {
  return value.trim().toLowerCase().startsWith("manual://");
}

export function mapRecipeImportToCard(record: RecipeImportRecord): RecipeCardItem {
  const primaryRecipe = record.recipes_json[0] ?? null;
  const manualRecord = isManualRecipeUrl(record.submitted_url);

  return {
    id: record.id,
    title: primaryRecipe?.name ?? record.page_title ?? "Untitled recipe import",
    pageTitle: manualRecord ? record.page_title ?? "Manual recipe" : record.page_title,
    submittedUrl: manualRecord ? "Manual recipe" : record.submitted_url,
    createdAtLabel: formatDate(record.created_at),
    timesCooked: record.times_cooked,
    imageUrl: record.image_url,
    isFavorite: record.is_favorite,
    servings: record.servings,
    primaryRecipe,
  };
}

export async function getRecipeListPage(query: RecipeListQuery) {
  const response = await fetchRecipeImports(query);
  if (!response || !Array.isArray(response.items)) {
    throw new Error("Recipes API returned an invalid list response.");
  }

  return {
    ...response,
    items: response.items.map(mapRecipeImportToCard),
  };
}

export type HighlightedRecipes = {
  favorites: RecipeCardItem[];
  recent: RecipeCardItem[];
  totalCount: number;
  favoriteCount: number;
};

export async function getHighlightedRecipes(
  recentLimit = 5,
  favoriteLimit = 4,
): Promise<HighlightedRecipes> {
  const response = await fetchHighlightedRecipes(recentLimit, favoriteLimit);
  if (
    !response ||
    !Array.isArray(response.recent) ||
    !Array.isArray(response.favorites)
  ) {
    throw new Error("Recipes API returned an invalid highlights response.");
  }

  return {
    recent: response.recent.map(mapRecipeImportToCard),
    favorites: response.favorites.map(mapRecipeImportToCard),
    totalCount: response.total_count,
    favoriteCount: response.favorite_count,
  };
}

export async function getCuisineFacets(): Promise<CuisineFacet[]> {
  const response = await fetchCuisineFacets();
  if (!response || !Array.isArray(response.facets)) {
    throw new Error("Recipes API returned invalid cuisine filters.");
  }

  return response.facets;
}

export async function getRecipeImportDetail(recipeImportId: string) {
  const record = await fetchRecipeImportById(recipeImportId);

  if (!record || !Array.isArray(record.recipes_json)) {
    throw new Error("Recipes API returned an invalid detail response.");
  }

  return record;
}

export async function createManualRecipe(
  recipe: NormalizedRecipe,
  title?: string,
) {
  const record = await createManualRecipeImport(recipe, title);

  if (!record || !Array.isArray(record.recipes_json)) {
    throw new Error("Recipes API returned an invalid create response.");
  }

  return record;
}

export async function deleteRecipeImport(recipeImportId: string) {
  const response = await deleteRecipeImportRequest(recipeImportId);

  if (!response || typeof response.id !== "string" || !response.id.trim()) {
    throw new Error("Recipes API returned an invalid delete response.");
  }

  return response;
}

export async function adjustRecipeImportTimesCooked(
  recipeImportId: string,
  delta: -1 | 1,
) {
  const record = await updateRecipeImportTimesCooked(recipeImportId, delta);

  if (!record || !Array.isArray(record.recipes_json)) {
    throw new Error("Recipes API returned an invalid update response.");
  }

  return record;
}

export async function updateRecipeImportOverrides(
  recipeImportId: string,
  payload: UpdateRecipeOverridesPayload,
) {
  const record = await patchRecipeImportOverrides(recipeImportId, payload);

  if (!record || !Array.isArray(record.recipes_json)) {
    throw new Error("Recipes API returned an invalid update response.");
  }

  return record;
}

export async function updateRecipeImportVariants(
  recipeImportId: string,
  payload: UpdateRecipeVariantsPayload,
) {
  const record = await putRecipeImportVariants(recipeImportId, payload);

  if (!record || !Array.isArray(record.recipes_json)) {
    throw new Error("Recipes API returned an invalid update response.");
  }

  return record;
}

export async function updateRecipeImportMetadata(
  recipeImportId: string,
  payload: UpdateRecipeMetadataPayload,
) {
  const record = await patchRecipeImportMetadata(recipeImportId, payload);

  if (!record || !Array.isArray(record.recipes_json)) {
    throw new Error("Recipes API returned an invalid metadata response.");
  }

  return record;
}

export async function toggleFavorite(recipeImportId: string) {
  const record = await toggleRecipeImportFavorite(recipeImportId);

  if (!record || !Array.isArray(record.recipes_json)) {
    throw new Error("Recipes API returned an invalid favorite response.");
  }

  return record;
}

export async function updateRecipeServings(
  recipeImportId: string,
  servings: number,
) {
  const record = await updateRecipeImportServings(recipeImportId, servings);

  if (!record || !Array.isArray(record.recipes_json)) {
    throw new Error("Recipes API returned an invalid servings response.");
  }

  return record;
}

export type RecipeListPageData = Omit<
  PaginatedRecipeImportsResponse,
  "items"
> & {
  items: RecipeCardItem[];
};
