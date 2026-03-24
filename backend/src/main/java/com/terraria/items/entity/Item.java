package com.terraria.items.entity;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Index;
import jakarta.persistence.OneToMany;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

@Entity
@Table(
        name = "items",
        indexes = {
                @Index(name = "idx_items_item_id", columnList = "item_id", unique = true),
                @Index(name = "idx_items_name", columnList = "name")
        }
)
public class Item {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "item_id", nullable = false, unique = true)
    private Integer itemId;

    @Column(nullable = false, length = 255)
    private String name;

    @OneToOne(mappedBy = "item", cascade = CascadeType.ALL, orphanRemoval = true, fetch = FetchType.LAZY)
    private Recipe recipe;

    @OneToMany(mappedBy = "item", cascade = CascadeType.ALL, orphanRemoval = true)
    private List<UsedInRecipeEntry> usedInRecipes = new ArrayList<>();

    public Long getId() {
        return id;
    }

    public Integer getItemId() {
        return itemId;
    }

    public void setItemId(Integer itemId) {
        this.itemId = itemId;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public Recipe getRecipe() {
        return recipe;
    }

    public void setRecipe(Recipe recipe) {
        if (this.recipe != null) {
            this.recipe.setItem(null);
        }
        this.recipe = recipe;
        if (recipe != null) {
            recipe.setItem(this);
        }
    }

    public List<UsedInRecipeEntry> getUsedInRecipes() {
        return usedInRecipes;
    }

    public void replaceUsedInRecipes(Collection<UsedInRecipeEntry> entries) {
        usedInRecipes.clear();
        if (entries == null) {
            return;
        }
        for (UsedInRecipeEntry entry : entries) {
            addUsedInRecipe(entry);
        }
    }

    public void addUsedInRecipe(UsedInRecipeEntry entry) {
        usedInRecipes.add(entry);
        entry.setItem(this);
    }
}
