package muldang.org;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface Buildings extends JpaRepository<Building, Long> {
    List<Building> findAllByOrderByName();

    boolean existsByName(String name);
}
