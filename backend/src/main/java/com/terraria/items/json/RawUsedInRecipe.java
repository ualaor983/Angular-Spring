package com.terraria.items.json;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record RawUsedInRecipe(
        String result,
        Integer quantity
) {
}
