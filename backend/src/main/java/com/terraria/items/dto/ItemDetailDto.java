package com.terraria.items.dto;

import java.util.List;

public record ItemDetailDto(
        Integer itemId,
        String name,
        RecipeDto recipe,
        List<UsedInRecipeDto> usedInRecipes
) {
}
