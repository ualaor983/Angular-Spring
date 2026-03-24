package com.terraria.items.dto;

import java.util.List;

public record RecipeDto(
        String station,
        List<IngredientDto> ingredients
) {
}
