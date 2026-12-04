import { Button, ButtonGroup, HStack, Text } from "@chakra-ui/react";

type RecipeVariantSwitcherProps = {
  names: string[];
  activeIndex: number;
  isDisabled?: boolean;
  onSelect: (index: number) => void;
};

export function RecipeVariantSwitcher({
  names,
  activeIndex,
  isDisabled = false,
  onSelect,
}: RecipeVariantSwitcherProps) {
  return (
    <HStack spacing={3} wrap="wrap">
      <Text fontSize="sm" fontWeight="600" color="gray.600">
        Version
      </Text>
      <ButtonGroup
        size="sm"
        isAttached
        colorScheme="brand"
        role="group"
        aria-label="Recipe version"
      >
        {names.map((name, index) => {
          const isActive = index === activeIndex;
          return (
            <Button
              key={name}
              variant={isActive ? "solid" : "outline"}
              aria-pressed={isActive}
              isDisabled={isDisabled}
              onClick={() => onSelect(index)}
            >
              {name}
            </Button>
          );
        })}
      </ButtonGroup>
    </HStack>
  );
}
