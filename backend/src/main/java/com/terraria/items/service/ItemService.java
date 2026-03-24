package com.terraria.items.service;

import com.terraria.items.dto.IngredientDto;
import com.terraria.items.dto.ItemDetailDto;
import com.terraria.items.dto.ItemSummaryDto;
import com.terraria.items.dto.PageResponse;
import com.terraria.items.dto.RecipeDto;
import com.terraria.items.dto.UsedInRecipeDto;
import com.terraria.items.entity.Ingredient;
import com.terraria.items.entity.Item;
import com.terraria.items.entity.Recipe;
import com.terraria.items.entity.UsedInRecipeEntry;
import com.terraria.items.repository.ItemRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;

@Service
@Transactional(readOnly = true)
public class ItemService {

    private final ItemRepository itemRepository;

    public ItemService(ItemRepository itemRepository) {
        this.itemRepository = itemRepository;
    }

    public PageResponse<ItemSummaryDto> getItems(int page, int size) {
        Page<Item> items = itemRepository.findAll(buildPageable(page, size));
        return toPageResponse(items);
    }

    public List<ItemSummaryDto> getAllItems() {
        return itemRepository.findAll(Sort.by(Sort.Direction.ASC, "itemId")).stream()
                .map(this::toSummaryDto)
                .toList();
    }

    public PageResponse<ItemSummaryDto> searchItems(String name, String station, int page, int size) {
        Page<Item> items = itemRepository.search(normalizeFilter(name), normalizeFilter(station), buildPageable(page, size));
        return toPageResponse(items);
    }

    public ItemDetailDto getItemByItemId(int itemId) {
        Item item = itemRepository.findByItemId(itemId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Item not found with item_id " + itemId));

        RecipeDto recipeDto = null;
        Recipe recipe = item.getRecipe();
        if (recipe != null) {
            List<IngredientDto> ingredients = recipe.getIngredients().stream()
                    .map(this::toIngredientDto)
                    .toList();
            recipeDto = new RecipeDto(recipe.getStation(), ingredients);
        }

        List<UsedInRecipeDto> usedInRecipes = item.getUsedInRecipes().stream()
                .map(this::toUsedInRecipeDto)
                .toList();

        return new ItemDetailDto(item.getItemId(), item.getName(), recipeDto, usedInRecipes);
    }

    private Pageable buildPageable(int page, int size) {
        return PageRequest.of(page, size, Sort.by(Sort.Direction.ASC, "itemId"));
    }

    private PageResponse<ItemSummaryDto> toPageResponse(Page<Item> page) {
        List<ItemSummaryDto> content = page.getContent().stream()
                .map(this::toSummaryDto)
                .toList();

        return new PageResponse<>(
                content,
                page.getNumber(),
                page.getSize(),
                page.getTotalElements(),
                page.getTotalPages(),
                page.isLast()
        );
    }

    private ItemSummaryDto toSummaryDto(Item item) {
        String station = item.getRecipe() != null ? item.getRecipe().getStation() : null;
        return new ItemSummaryDto(item.getItemId(), item.getName(), station);
    }

    private IngredientDto toIngredientDto(Ingredient ingredient) {
        return new IngredientDto(ingredient.getName(), ingredient.getQuantity());
    }

    private UsedInRecipeDto toUsedInRecipeDto(UsedInRecipeEntry entry) {
        return new UsedInRecipeDto(entry.getResult(), entry.getQuantity());
    }

    private String normalizeFilter(String value) {
        if (value == null) {
            return null;
        }
        String trimmed = value.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }
}
