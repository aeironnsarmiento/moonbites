import { Card, CardBody, Stack } from "@chakra-ui/react";
import { useState } from "react";

import { useConfirmDialog } from "../../hooks/useConfirmDialog";
import { useServingsScale } from "../../hooks/useServingsScale";
import { useToggleFavorite } from "../../hooks/useToggleFavorite";
import type {
  NormalizedRecipe,
  RecipeTextOverrides,
  UpdateRecipeMetadataPayload,
} from "../../types/recipe";
import {
  getRecipeTextOverrides,
  resolveRows,
  type RecipeRow,
} from "../../utils/recipeOverrides";
import { scaleIngredients } from "../../utils/scaleIngredients";
import type { RecipeVideo } from "../../utils/videoEmbed";
import { DeleteRecipeDialog } from "./DeleteRecipeDialog";
import { NutritionFactsPanel } from "./NutritionFactsPanel";
import { RecipeDetailEditor } from "./RecipeDetailEditor";
import { RecipeDetailHeader } from "./RecipeDetailHeader";
import { RecipeDetailHero } from "./RecipeDetailHero";
import { RecipeDetailView } from "./RecipeDetailView";
import { RecipeVariantSwitcher } from "./RecipeVariantSwitcher";
import type { VisibleIngredientSection } from "./RecipeIngredientsDisplay";
import { useRecipeEditDraft } from "./hooks/useRecipeEditDraft";
import "./RecipeDetailCard.scss";

type RecipeDetailCardProps = {
  recipeImportId: string;
  recipe: NormalizedRecipe;
  recipeIndex: number;
  recordTitle: string | null;
  timesCooked: number;
  imageUrl: string | null;
  isFavorite: boolean;
  servings: number | null;
  sourceUrl: string;
  fallbackVideoUrl?: string | null;
  video?: RecipeVideo | null;
  overrides?: RecipeTextOverrides;
  isUpdatingTimesCooked?: boolean;
  isSavingOverrides?: boolean;
  isSavingServings?: boolean;
  isSavingMetadata?: boolean;
  isDeleting?: boolean;
  onAdjustTimesCooked?: (delta: -1 | 1) => Promise<void>;
  onDelete?: () => Promise<void>;
  onSaveServings?: (servings: number) => Promise<void>;
  onSaveMetadata?: (metadata: UpdateRecipeMetadataPayload) => Promise<void>;
  onSaveOverrides?: (
    recipeIndex: number,
    overrides: RecipeTextOverrides,
  ) => Promise<void>;
  showTimesCookedControls?: boolean;
  canEdit?: boolean;
  // Names of the recipe's versions, main version first. Shown as a switcher
  // when there are two or more; `overrides` is the active version's layout.
  variantNames?: string[];
  activeVariantIndex?: number;
  onSelectVariant?: (index: number) => void;
};

function buildVisibleIngredientSections(
  recipe: NormalizedRecipe,
  rows: RecipeRow[],
): VisibleIngredientSection[] | null {
  if (!recipe.ingredientSections || recipe.ingredientSections.length === 0) {
    return null;
  }

  const sectionBySource = recipe.ingredientSections.flatMap(
    (section, sectionIndex) => section.items.map(() => sectionIndex),
  );
  const sections = recipe.ingredientSections.map((section) => ({
    title: section.title,
    rows: [] as RecipeRow[],
  }));

  // Parsed rows stay in their parsed section; added rows follow the row
  // above them.
  let sectionIndex = 0;
  rows.forEach((row) => {
    if (row.source !== null) {
      sectionIndex = sectionBySource[row.source] ?? sectionIndex;
    }
    sections[sectionIndex].rows.push(row);
  });

  return sections.filter((section) => section.rows.length > 0);
}

export function RecipeDetailCard({
  recipeImportId,
  recipe,
  recipeIndex,
  recordTitle,
  timesCooked,
  imageUrl,
  isFavorite,
  servings,
  sourceUrl,
  fallbackVideoUrl = null,
  video = null,
  overrides,
  isUpdatingTimesCooked = false,
  isSavingOverrides = false,
  isSavingServings = false,
  isSavingMetadata = false,
  isDeleting = false,
  onAdjustTimesCooked,
  onDelete,
  onSaveServings,
  onSaveMetadata,
  onSaveOverrides,
  showTimesCookedControls = false,
  canEdit = true,
  variantNames = [],
  activeVariantIndex = 0,
  onSelectVariant,
}: RecipeDetailCardProps) {
  const toggleFavorite = useToggleFavorite(recipeImportId);
  const servingsScale = useServingsScale(recipeImportId, servings);
  const savedOverrides = getRecipeTextOverrides(overrides);
  const visibleIngredients = resolveRows(
    recipe.ingredients,
    savedOverrides.ingredients,
  );
  const scaledIngredientTexts = scaleIngredients(
    visibleIngredients.map((row) => row.text),
    servingsScale.scaleFactor,
  );
  const scaledIngredientRows = visibleIngredients.map((row, index) => ({
    ...row,
    text: scaledIngredientTexts[index],
  }));
  const ingredientSections = buildVisibleIngredientSections(
    recipe,
    scaledIngredientRows,
  );
  const visibleInstructions = resolveRows(
    recipe.instructions,
    savedOverrides.instructions,
  );
  const deleteDialog = useConfirmDialog();
  const [deleteError, setDeleteError] = useState("");
  const editDraft = useRecipeEditDraft({
    recipe,
    recipeIndex,
    recordTitle,
    imageUrl,
    sourceUrl,
    fallbackVideoUrl,
    visibleIngredients,
    visibleInstructions,
    canEditMetadata: canEdit && showTimesCookedControls,
    onSaveMetadata,
    onSaveOverrides,
  });

  const metadataItems = [
    recipe.recipeYield ? { label: "Yield", value: recipe.recipeYield } : null,
    recipe.cookTime ? { label: "Cook time", value: recipe.cookTime } : null,
    recipe.recipeCuisine && recipe.recipeCuisine.length > 0
      ? { label: "Cuisine", value: recipe.recipeCuisine.join(", ") }
      : null,
  ].filter((item): item is { label: string; value: string } => item !== null);

  const openDeleteDialog = () => {
    editDraft.setSaveError("");
    setDeleteError("");
    deleteDialog.open();
  };

  const closeDeleteDialog = () => {
    if (!isDeleting) {
      deleteDialog.close();
    }
  };

  const handleDeleteRecipe = async () => {
    if (!onDelete) {
      return;
    }

    setDeleteError("");

    try {
      await deleteDialog.confirm(onDelete);
    } catch (error) {
      setDeleteError(
        error instanceof Error ? error.message : "Unable to delete recipe.",
      );
    }
  };
  const isDeleteProcessing = isDeleting || deleteDialog.isProcessing;
  const isBusy = isSavingOverrides || isSavingMetadata || isDeleteProcessing;
  const servingsControls = {
    currentServings: servingsScale.currentServings,
    originalServings: servingsScale.originalServings,
    isSaving: isSavingServings,
    onDecrement: servingsScale.decrement,
    onIncrement: servingsScale.increment,
    onSaveDefault: canEdit ? onSaveServings : undefined,
  };

  return (
    <Card className="recipeDetailCard">
      <RecipeDetailHero
        imageUrl={imageUrl}
        title={recipe.name}
        video={video}
        isFavorite={isFavorite}
        isTogglingFavorite={toggleFavorite.isPending}
        onToggleFavorite={
          canEdit
            ? () => {
                void toggleFavorite.mutateAsync();
              }
            : undefined
        }
      />
      <CardBody>
        <Stack spacing={6}>
          <RecipeDetailHeader
            title={recipe.name}
            metadataItems={metadataItems}
            timesCooked={timesCooked}
            isEditing={editDraft.isEditing}
            canEdit={canEdit}
            showTimesCookedControls={showTimesCookedControls}
            isUpdatingTimesCooked={isUpdatingTimesCooked}
            isBusy={isBusy}
            hasUnsavedChanges={editDraft.hasUnsavedChanges}
            onAdjustTimesCooked={onAdjustTimesCooked}
            onStartEditing={editDraft.startEditing}
            onCancelEditing={editDraft.cancelEditing}
            onSaveEdits={() => {
              void editDraft.save();
            }}
            onOpenDeleteDialog={openDeleteDialog}
            canDelete={canEdit && showTimesCookedControls && Boolean(onDelete)}
          />

          {variantNames.length > 1 && onSelectVariant ? (
            <RecipeVariantSwitcher
              names={variantNames}
              activeIndex={activeVariantIndex}
              isDisabled={editDraft.isEditing || isBusy}
              onSelect={onSelectVariant}
            />
          ) : null}

          {editDraft.isEditing ? (
            <RecipeDetailEditor
              recipeImportId={recipeImportId}
              recipe={recipe}
              showMetadataDivider={metadataItems.length > 0}
              showMetadataEditor={canEdit && showTimesCookedControls}
              draftIngredients={editDraft.draftIngredients}
              draftInstructions={editDraft.draftInstructions}
              draftTitle={editDraft.draftTitle}
              draftYield={editDraft.draftYield}
              draftImageUrl={editDraft.draftImageUrl}
              draftSourceUrl={editDraft.draftSourceUrl}
              draftFallbackVideoUrl={editDraft.draftFallbackVideoUrl}
              canEmbedSourceVideo={Boolean(video && !video.isFallback)}
              scaledIngredientRows={scaledIngredientRows}
              ingredientSections={ingredientSections}
              scaleFactor={servingsScale.scaleFactor}
              servingsControls={servingsControls}
              saveError={editDraft.saveError}
              onChangeIngredients={editDraft.setDraftIngredients}
              onChangeInstructions={editDraft.setDraftInstructions}
              onChangeTitle={editDraft.setDraftTitle}
              onChangeYield={editDraft.setDraftYield}
              onChangeImageUrl={editDraft.setDraftImageUrl}
              onChangeSourceUrl={editDraft.setDraftSourceUrl}
              onChangeFallbackVideoUrl={editDraft.setDraftFallbackVideoUrl}
            />
          ) : (
            <RecipeDetailView
              showMetadataDivider={metadataItems.length > 0}
              scaledIngredientRows={scaledIngredientRows}
              ingredientSections={ingredientSections}
              instructionRows={visibleInstructions}
              scaleFactor={servingsScale.scaleFactor}
              servingsControls={servingsControls}
              error={deleteError}
            />
          )}

          <NutritionFactsPanel
            nutrition={recipe.nutrition}
            recordServings={servings}
            currentServings={servingsScale.currentServings}
          />
        </Stack>
      </CardBody>
      <DeleteRecipeDialog
        isOpen={deleteDialog.isOpen}
        isDeleting={isDeleteProcessing}
        onClose={closeDeleteDialog}
        onDelete={() => {
          void handleDeleteRecipe();
        }}
      />
    </Card>
  );
}
