package com.terraria.items.json;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

import java.util.List;

@JsonIgnoreProperties(ignoreUnknown = true)
public record RawRecipe(
        List<RawIngredient> ingredients,
        String station
) {
}
