package com.terraria.items.json;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

import java.util.List;

@JsonIgnoreProperties(ignoreUnknown = true)
public record RawItem(
        String name,
        @JsonProperty("item_id")
        Integer itemId,
        RawRecipe recipe,
        @JsonProperty("used_in_recipes")
        List<RawUsedInRecipe> usedInRecipes
) {
}
