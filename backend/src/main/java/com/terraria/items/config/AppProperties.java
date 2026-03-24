package com.terraria.items.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app")
public class AppProperties {

    private final Cors cors = new Cors();
    private final Data data = new Data();

    public Cors getCors() {
        return cors;
    }

    public Data getData() {
        return data;
    }

    public static class Cors {
        private String allowedOrigin = "http://localhost:4200";

        public String getAllowedOrigin() {
            return allowedOrigin;
        }

        public void setAllowedOrigin(String allowedOrigin) {
            this.allowedOrigin = allowedOrigin;
        }
    }

    public static class Data {
        private boolean enabled = true;
        private String itemsJsonPath = "scripts/items.json";

        public boolean isEnabled() {
            return enabled;
        }

        public void setEnabled(boolean enabled) {
            this.enabled = enabled;
        }

        public String getItemsJsonPath() {
            return itemsJsonPath;
        }

        public void setItemsJsonPath(String itemsJsonPath) {
            this.itemsJsonPath = itemsJsonPath;
        }
    }
}
