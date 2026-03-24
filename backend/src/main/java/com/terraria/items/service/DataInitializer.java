package com.terraria.items.service;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraria.items.config.AppProperties;
import com.terraria.items.entity.Ingredient;
import com.terraria.items.entity.Item;
import com.terraria.items.entity.Recipe;
import com.terraria.items.entity.UsedInRecipeEntry;
import com.terraria.items.json.RawIngredient;
import com.terraria.items.json.RawItem;
import com.terraria.items.json.RawRecipe;
import com.terraria.items.json.RawUsedInRecipe;
import com.terraria.items.repository.ItemRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.core.io.Resource;
import org.springframework.core.io.ResourceLoader;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

@Component
@ConditionalOnProperty(value = "app.data.enabled", havingValue = "true", matchIfMissing = true)
public class DataInitializer implements ApplicationRunner {

    private static final Logger LOGGER = LoggerFactory.getLogger(DataInitializer.class);

    private final ItemRepository itemRepository;
    private final ObjectMapper objectMapper;
    private final ResourceLoader resourceLoader;
    private final AppProperties appProperties;

    public DataInitializer(
            ItemRepository itemRepository,
            ObjectMapper objectMapper,
            ResourceLoader resourceLoader,
            AppProperties appProperties
    ) {
        this.itemRepository = itemRepository;
        this.objectMapper = objectMapper;
        this.resourceLoader = resourceLoader;
        this.appProperties = appProperties;
    }

    @Override
    @Transactional
    public void run(ApplicationArguments args) throws Exception {
        if (itemRepository.count() > 0) {
            LOGGER.info("Skipping JSON import because the database already contains data.");
            return;
        }

        List<RawItem> rawItems = loadItems();
        Map<Integer, RawItem> normalizedItems = normalize(rawItems);
        List<Item> entities = normalizedItems.values().stream()
                .map(this::toEntity)
                .toList();

        itemRepository.saveAll(entities);
        LOGGER.info("Imported {} Terraria items into PostgreSQL.", entities.size());
    }

    private List<RawItem> loadItems() throws IOException {
        try (InputStream inputStream = openItemsStream()) {
            return objectMapper.readValue(inputStream, new TypeReference<>() {
            });
        }
    }

    private InputStream openItemsStream() throws IOException {
        String configuredPath = appProperties.getData().getItemsJsonPath();
        List<Path> candidates = resolveCandidatePaths(configuredPath);

        for (Path candidate : candidates) {
            if (Files.isRegularFile(candidate)) {
                LOGGER.info("Loading Terraria items from {}.", candidate.toAbsolutePath().normalize());
                return Files.newInputStream(candidate);
            }
        }

        Resource classpathResource = resourceLoader.getResource("classpath:data/items.json");
        if (classpathResource.exists()) {
            LOGGER.info("Loading Terraria items from classpath:data/items.json.");
            return classpathResource.getInputStream();
        }

        throw new IOException("Unable to locate items.json. Checked: " + candidates);
    }

    private List<Path> resolveCandidatePaths(String configuredPath) {
        List<Path> candidates = new ArrayList<>();
        Path userDir = Path.of(System.getProperty("user.dir"));

        if (StringUtils.hasText(configuredPath)) {
            Path configured = Path.of(configuredPath);
            candidates.add(configured);
            candidates.add(userDir.resolve(configured));
            candidates.add(userDir.resolve("..").resolve(configured));
        }

        candidates.add(userDir.resolve("scripts/items.json"));
        candidates.add(userDir.resolve("../scripts/items.json"));
        candidates.add(userDir.resolve("data/items.json"));

        return candidates.stream()
                .map(Path::normalize)
                .distinct()
                .toList();
    }

    private Map<Integer, RawItem> normalize(List<RawItem> rawItems) {
        Map<Integer, RawItem> uniqueItems = new LinkedHashMap<>();
        Set<Integer> duplicateItemIds = new LinkedHashSet<>();

        for (RawItem rawItem : rawItems) {
            if (rawItem.itemId() == null || !StringUtils.hasText(rawItem.name())) {
                continue;
            }
            RawItem previous = uniqueItems.putIfAbsent(rawItem.itemId(), rawItem);
            if (previous != null) {
                duplicateItemIds.add(rawItem.itemId());
            }
        }

        if (!duplicateItemIds.isEmpty()) {
            LOGGER.warn("Skipped {} duplicated item_id values from the JSON dataset: {}", duplicateItemIds.size(), duplicateItemIds);
        }

        return uniqueItems;
    }

    private Item toEntity(RawItem rawItem) {
        Item item = new Item();
        item.setItemId(rawItem.itemId());
        item.setName(rawItem.name().trim());

        Recipe recipe = toRecipe(rawItem.recipe());
        if (recipe != null) {
            item.setRecipe(recipe);
        }

        List<UsedInRecipeEntry> usedInRecipes = rawItem.usedInRecipes() == null
                ? List.of()
                : rawItem.usedInRecipes().stream()
                .map(this::toUsedInRecipeEntry)
                .filter(entry -> entry != null)
                .toList();
        item.replaceUsedInRecipes(usedInRecipes);

        return item;
    }

    private Recipe toRecipe(RawRecipe rawRecipe) {
        if (rawRecipe == null) {
            return null;
        }

        boolean hasStation = StringUtils.hasText(rawRecipe.station());
        boolean hasIngredients = rawRecipe.ingredients() != null && !rawRecipe.ingredients().isEmpty();
        if (!hasStation && !hasIngredients) {
            return null;
        }

        Recipe recipe = new Recipe();
        recipe.setStation(cleanText(rawRecipe.station()));

        if (rawRecipe.ingredients() != null) {
            List<Ingredient> ingredients = rawRecipe.ingredients().stream()
                    .map(this::toIngredient)
                    .filter(ingredient -> ingredient != null)
                    .toList();
            recipe.replaceIngredients(ingredients);
        }

        return recipe;
    }

    private Ingredient toIngredient(RawIngredient rawIngredient) {
        if (rawIngredient == null || !StringUtils.hasText(rawIngredient.name())) {
            return null;
        }

        Ingredient ingredient = new Ingredient();
        ingredient.setName(rawIngredient.name().trim());
        ingredient.setQuantity(rawIngredient.quantity() != null ? rawIngredient.quantity() : 1);
        return ingredient;
    }

    private UsedInRecipeEntry toUsedInRecipeEntry(RawUsedInRecipe rawUsedInRecipe) {
        if (rawUsedInRecipe == null || !StringUtils.hasText(rawUsedInRecipe.result())) {
            return null;
        }

        UsedInRecipeEntry entry = new UsedInRecipeEntry();
        entry.setResult(rawUsedInRecipe.result().trim());
        entry.setQuantity(rawUsedInRecipe.quantity() != null ? rawUsedInRecipe.quantity() : 1);
        return entry;
    }

    private String cleanText(String value) {
        if (!StringUtils.hasText(value)) {
            return null;
        }
        return value.trim();
    }
}
