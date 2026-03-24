package com.terraria.items.controller;

import com.terraria.items.dto.ItemDetailDto;
import com.terraria.items.dto.ItemSummaryDto;
import com.terraria.items.dto.PageResponse;
import com.terraria.items.service.ItemService;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.PositiveOrZero;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Validated
@RequestMapping("/api/items")
public class ItemController {

    private final ItemService itemService;

    public ItemController(ItemService itemService) {
        this.itemService = itemService;
    }

    @GetMapping
    public PageResponse<ItemSummaryDto> getItems(
            @RequestParam(defaultValue = "0") @PositiveOrZero int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size
    ) {
        return itemService.getItems(page, size);
    }

    @GetMapping("/all")
    public java.util.List<ItemSummaryDto> getAllItems() {
        return itemService.getAllItems();
    }

    @GetMapping("/search")
    public PageResponse<ItemSummaryDto> searchItems(
            @RequestParam(required = false) String name,
            @RequestParam(required = false) String station,
            @RequestParam(defaultValue = "0") @PositiveOrZero int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size
    ) {
        return itemService.searchItems(name, station, page, size);
    }

    @GetMapping("/{itemId}")
    public ItemDetailDto getItemByItemId(@PathVariable @Positive int itemId) {
        return itemService.getItemByItemId(itemId);
    }
}
