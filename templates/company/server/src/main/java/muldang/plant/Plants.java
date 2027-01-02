package muldang.plant;

import java.util.Optional;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

interface Plants extends JpaRepository<Plant, Long> {
    @Query("""
        select new muldang.plant.PlantLine(p.id, p.name, b.name, p.floor, d.id, d.name)
        from Plant p join p.building b join p.department d
        where p.retired = false
          and (:department is null or d.id = :department)
          and (:building is null or b.id = :building)
          and (:words = '' or lower(p.name) like lower(concat('%', :words, '%')))
        order by d.name, b.name, p.floor, p.name, p.id""")
    Page<PlantLine> find(Long department, Long building, String words, Pageable page);

    @EntityGraph(attributePaths = {"building", "department"})
    Optional<Plant> findByIdAndRetiredFalse(long id);

    @Query("""
        select count(p) from Plant p where p.retired = false and p.department.id = :department
          and not exists (select 1 from Plan c where c.plant = p and c.kind = muldang.rule.CareKind.WATER)""")
    long countWithoutWater(long department);
}
