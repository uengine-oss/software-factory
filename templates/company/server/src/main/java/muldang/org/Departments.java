package muldang.org;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface Departments extends JpaRepository<Department, Long> {
    List<Department> findAllByOrderByName();

    boolean existsByName(String name);
}
