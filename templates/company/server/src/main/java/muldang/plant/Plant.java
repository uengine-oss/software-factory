package muldang.plant;

import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import muldang.org.Building;
import muldang.org.Department;
import muldang.rule.PlantName;

/** 화분이나 조경 하나. 치운 것은 지우지 않고 retired 로 남긴다. */
@Entity
@Table(name = "plants")
public class Plant {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private String name;
    @ManyToOne(fetch = FetchType.LAZY)
    private Building building;
    private String floor;
    @ManyToOne(fetch = FetchType.LAZY)
    private Department department;
    private boolean retired;

    protected Plant() {
    }

    public Plant(String name, Building building, String floor, Department department) {
        this.name = PlantName.checked(name);
        this.building = building;
        this.floor = floor;
        this.department = department;
    }

    public void retire() {
        retired = true;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public Building getBuilding() {
        return building;
    }

    public String getFloor() {
        return floor;
    }

    public Department getDepartment() {
        return department;
    }

    public boolean isRetired() {
        return retired;
    }
}
