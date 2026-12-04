import {
  Button,
  Heading,
  HStack,
  Link,
  Spinner,
  Stack,
  Text,
} from "@chakra-ui/react";
import { useMemo, useState } from "react";
import { Link as RouterLink, useNavigate, useParams } from "react-router-dom";

import { RecipeDetailCard } from "../../components/RecipeDetailCard/RecipeDetailCard";
import { StatusBanner } from "../../components/StatusBanner/StatusBanner";
import { useAuth } from "../../hooks/useAuth";
import { useRecipeDetail } from "../../hooks/useRecipeDetail";
import type {
  RecipeImportRecord,
  RecipeTextOverrides,
} from "../../types/recipe";
import { resolveRecipeVideo } from "../../utils/videoEmbed";
import "./RecipePage.scss";

function isManualRecipeUrl(value: string) {
  return value.trim().toLowerCase().startsWith("manual://");
}

// A parsed recipe's versions, main version first: name and row layout.
function getRecipeVersions(record: RecipeImportRecord, recipeIndex: number) {
  const key = String(recipeIndex);
  const variantSet = record.recipe_variants_json?.[key];
  const variants = variantSet?.variants ?? [];

  return [
    {
      name: variantSet?.base_name ?? "Original",
      overrides: record.recipe_overrides_json[key],
    },
    ...variants.map(({ name, ingredients, instructions }) => ({
      name,
      overrides: { ingredients, instructions },
    })),
  ];
}

export function RecipePage() {
  const navigate = useNavigate();
  const { recipeImportId } = useParams();
  const { isAdmin } = useAuth();
  const [savingRecipeIndex, setSavingRecipeIndex] = useState<number | null>(
    null,
  );
  // Shown version per "recordId:recipeIndex"; 0 is the main version. Keyed by
  // record so moving to another recipe doesn't carry a selection over.
  const [activeVersions, setActiveVersions] = useState<Record<string, number>>(
    {},
  );
  const {
    error,
    isLoading,
    isDeleting,
    isSavingOverrides,
    isUpdatingTimesCooked,
    isSavingServings,
    isSavingMetadata,
    deleteRecipe,
    recipeImport,
    saveServings,
    saveMetadata,
    saveOverrides,
    saveVariants,
    updateTimesCooked,
  } = useRecipeDetail(recipeImportId);

  const video = useMemo(
    () =>
      recipeImport
        ? resolveRecipeVideo({
            submittedUrl: recipeImport.submitted_url,
            finalUrl: recipeImport.final_url,
            fallbackVideoUrl: recipeImport.fallback_video_url,
          })
        : null,
    [recipeImport],
  );

  const getActiveVersion = (
    record: RecipeImportRecord,
    recipeIndex: number,
    versionCount: number,
  ) =>
    Math.min(
      activeVersions[`${record.id}:${recipeIndex}`] ?? 0,
      versionCount - 1,
    );

  const handleSaveOverrides = async (
    recipeIndex: number,
    overrides: RecipeTextOverrides,
  ) => {
    setSavingRecipeIndex(recipeIndex);

    try {
      const variantSet =
        recipeImport?.recipe_variants_json?.[String(recipeIndex)];
      const versionIndex =
        recipeImport && variantSet
          ? getActiveVersion(
              recipeImport,
              recipeIndex,
              variantSet.variants.length + 1,
            )
          : 0;

      if (variantSet && versionIndex > 0) {
        // Edits made while a variant is shown belong to that variant.
        await saveVariants({
          recipeIndex,
          baseName: variantSet.base_name,
          variants: variantSet.variants.map((variant, index) =>
            index === versionIndex - 1 ? { ...variant, ...overrides } : variant,
          ),
        });
      } else {
        await saveOverrides({ recipeIndex, overrides });
      }
    } finally {
      setSavingRecipeIndex(null);
    }
  };

  const handleDeleteRecipe = async () => {
    await deleteRecipe();
    navigate("/recipes");
  };

  return (
    <Stack spacing={8} className="recipePage">
      <Stack spacing={4}>
        <HStack justify="space-between" wrap="wrap">
          <Stack spacing={2}>
            <Text color="brand.600" fontWeight="700" fontSize="sm">
              Recipe detail
            </Text>
            <Heading size="xl">
              {recipeImport?.page_title ?? "Saved recipe import"}
            </Heading>
          </Stack>

          <Button as={RouterLink} to="/recipes" variant="outline">
            Back to recipe list
          </Button>
        </HStack>

        {recipeImport ? (
          <Text color="gray.500">
            Source:{" "}
            {isManualRecipeUrl(recipeImport.submitted_url) ? (
              // A manual:// sentinel is provenance, not somewhere to navigate.
              "Manual recipe"
            ) : (
              <Link
                href={recipeImport.submitted_url}
                isExternal
                color="brand.700"
                textDecoration="underline"
              >
                {recipeImport.submitted_url}
              </Link>
            )}
          </Text>
        ) : null}
      </Stack>

      {isLoading ? (
        <Stack align="center" py={16}>
          <Spinner size="xl" color="brand.600" />
          <Text color="gray.500">Loading recipe…</Text>
        </Stack>
      ) : null}

      {!isLoading ? <StatusBanner error={error} /> : null}

      {!isLoading && recipeImport ? (
        <Stack spacing={6}>
          {recipeImport.recipes_json.map((recipe, index) => {
            const versions = getRecipeVersions(recipeImport, index);
            const activeVersion = getActiveVersion(
              recipeImport,
              index,
              versions.length,
            );

            return (
              <RecipeDetailCard
                key={`${recipeImport.id}-${index}`}
                recipeImportId={recipeImport.id}
                recipe={recipe}
                recipeIndex={index}
                recordTitle={recipeImport.page_title}
                timesCooked={recipeImport.times_cooked}
                imageUrl={recipeImport.image_url}
                isFavorite={recipeImport.is_favorite}
                servings={recipeImport.servings}
                sourceUrl={recipeImport.submitted_url}
                fallbackVideoUrl={recipeImport.fallback_video_url}
                video={index === 0 ? video : null}
                overrides={versions[activeVersion].overrides}
                variantNames={versions.map((version) => version.name)}
                activeVariantIndex={activeVersion}
                onSelectVariant={(versionIndex) =>
                  setActiveVersions((current) => ({
                    ...current,
                    [`${recipeImport.id}:${index}`]: versionIndex,
                  }))
                }
                isUpdatingTimesCooked={isUpdatingTimesCooked}
                isSavingServings={isSavingServings}
                isSavingMetadata={isSavingMetadata}
                isSavingOverrides={
                  isSavingOverrides && savingRecipeIndex === index
                }
                isDeleting={isDeleting}
                onAdjustTimesCooked={updateTimesCooked}
                onDelete={index === 0 ? handleDeleteRecipe : undefined}
                onSaveServings={saveServings}
                onSaveMetadata={saveMetadata}
                onSaveOverrides={handleSaveOverrides}
                showTimesCookedControls={index === 0}
                canEdit={isAdmin}
              />
            );
          })}
        </Stack>
      ) : null}
    </Stack>
  );
}
