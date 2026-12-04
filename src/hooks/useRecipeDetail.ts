import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  adjustRecipeImportTimesCooked,
  deleteRecipeImport,
  getRecipeImportDetail,
  updateRecipeImportMetadata,
  updateRecipeServings,
  updateRecipeImportOverrides,
  updateRecipeImportVariants,
} from "../controllers/recipeController";
import type {
  RecipeImportRecord,
  UpdateRecipeMetadataPayload,
  UpdateRecipeOverridesPayload,
  UpdateRecipeVariantsPayload,
} from "../types/recipe";
import {
  invalidateRecipeQueries,
  recipeDetailKey,
} from "./recipeQueryKeys";

export function useRecipeDetail(recipeImportId: string | undefined) {
  const queryClient = useQueryClient();
  const query = useQuery<RecipeImportRecord>({
    queryKey: recipeDetailKey(recipeImportId ?? ""),
    queryFn: async () => {
      if (!recipeImportId) {
        throw new Error("Missing recipe id.");
      }

      return getRecipeImportDetail(recipeImportId);
    },
    enabled: Boolean(recipeImportId),
    staleTime: 1000 * 60 * 10,
  });

  const updateTimesCookedMutation = useMutation({
    mutationFn: ({ delta }: { delta: -1 | 1 }) => {
      if (!recipeImportId) {
        throw new Error("Missing recipe id.");
      }

      return adjustRecipeImportTimesCooked(recipeImportId, delta);
    },
    onSuccess: async (record) => {
      await invalidateRecipeQueries(queryClient, { detailId: record.id });
    },
  });

  const deleteRecipeMutation = useMutation({
    mutationFn: () => {
      if (!recipeImportId) {
        throw new Error("Missing recipe id.");
      }

      return deleteRecipeImport(recipeImportId);
    },
    onSuccess: async ({ id }) => {
      await invalidateRecipeQueries(queryClient);
      queryClient.removeQueries({ queryKey: recipeDetailKey(id), exact: true });
    },
  });

  const updateOverridesMutation = useMutation({
    mutationFn: (payload: UpdateRecipeOverridesPayload) => {
      if (!recipeImportId) {
        throw new Error("Missing recipe id.");
      }

      return updateRecipeImportOverrides(recipeImportId, payload);
    },
    onSuccess: async (record) => {
      await invalidateRecipeQueries(queryClient, { detailId: record.id });
    },
  });

  const updateVariantsMutation = useMutation({
    mutationFn: (payload: UpdateRecipeVariantsPayload) => {
      if (!recipeImportId) {
        throw new Error("Missing recipe id.");
      }

      return updateRecipeImportVariants(recipeImportId, payload);
    },
    onSuccess: async (record) => {
      await invalidateRecipeQueries(queryClient, { detailId: record.id });
    },
  });
  const saveEditsError =
    updateOverridesMutation.error ?? updateVariantsMutation.error;

  const updateServingsMutation = useMutation({
    mutationFn: (servings: number) => {
      if (!recipeImportId) {
        throw new Error("Missing recipe id.");
      }

      return updateRecipeServings(recipeImportId, servings);
    },
    onSuccess: async (record) => {
      await invalidateRecipeQueries(queryClient, { detailId: record.id });
    },
  });

  const updateMetadataMutation = useMutation({
    mutationFn: (payload: UpdateRecipeMetadataPayload) => {
      if (!recipeImportId) {
        throw new Error("Missing recipe id.");
      }

      return updateRecipeImportMetadata(recipeImportId, payload);
    },
    onSuccess: async (record) => {
      await invalidateRecipeQueries(queryClient, { detailId: record.id });
    },
  });

  const error = !recipeImportId
    ? "Missing recipe id."
    : query.error instanceof Error
      ? query.error.message
      : deleteRecipeMutation.error instanceof Error
        ? deleteRecipeMutation.error.message
      : updateTimesCookedMutation.error instanceof Error
        ? updateTimesCookedMutation.error.message
        : saveEditsError instanceof Error
          ? saveEditsError.message
          : updateServingsMutation.error instanceof Error
            ? updateServingsMutation.error.message
            : updateMetadataMutation.error instanceof Error
              ? updateMetadataMutation.error.message
              : query.error
                ? "Unable to load that recipe."
                : deleteRecipeMutation.error
                  ? "Unable to delete recipe."
                : updateTimesCookedMutation.error
                  ? "Unable to update cooked count."
                  : saveEditsError
                    ? "Unable to save recipe edits."
                    : updateServingsMutation.error
                      ? "Unable to update servings."
                      : updateMetadataMutation.error
                        ? "Unable to update recipe details."
                        : "";

  return {
    recipeImport: query.data ?? null,
    isLoading: recipeImportId ? query.isLoading : false,
    isFetching: query.isFetching,
    isDeleting: deleteRecipeMutation.isPending,
    isUpdatingTimesCooked: updateTimesCookedMutation.isPending,
    isSavingOverrides:
      updateOverridesMutation.isPending || updateVariantsMutation.isPending,
    isSavingServings: updateServingsMutation.isPending,
    isSavingMetadata: updateMetadataMutation.isPending,
    error,
    updateTimesCooked: async (delta: -1 | 1) => {
      await updateTimesCookedMutation.mutateAsync({ delta });
    },
    deleteRecipe: async () => {
      await deleteRecipeMutation.mutateAsync();
    },
    saveOverrides: async (payload: UpdateRecipeOverridesPayload) => {
      await updateOverridesMutation.mutateAsync(payload);
    },
    saveVariants: async (payload: UpdateRecipeVariantsPayload) => {
      await updateVariantsMutation.mutateAsync(payload);
    },
    saveServings: async (servings: number) => {
      await updateServingsMutation.mutateAsync(servings);
    },
    saveMetadata: async (payload: UpdateRecipeMetadataPayload) => {
      await updateMetadataMutation.mutateAsync(payload);
    },
    refresh: async () => {
      await query.refetch();
    },
  };
}
