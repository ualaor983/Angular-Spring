package com.terraria.items.json;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record RawIngredient(
        String name,
        Integer quantity
) {
}
