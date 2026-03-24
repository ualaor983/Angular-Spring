package com.terraria.items.repository;

import com.terraria.items.entity.Item;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.Optional;

public interface ItemRepository extends JpaRepository<Item, Long> {

    @Override
    @EntityGraph(attributePaths = {"recipe"})
    Page<Item> findAll(Pageable pageable);

    @EntityGraph(attributePaths = {"recipe"})
    @Query("""
            select i
            from Item i
            left join i.recipe r
            where (:name is null or :name = '' or lower(i.name) like lower(concat('%', :name, '%')))
              and (:station is null or :station = '' or (r is not null and lower(r.station) like lower(concat('%', :station, '%'))))
            """)
    Page<Item> search(
            @Param("name") String name,
            @Param("station") String station,
            Pageable pageable
    );

    @EntityGraph(attributePaths = {"recipe"})
    Optional<Item> findByItemId(Integer itemId);
}
