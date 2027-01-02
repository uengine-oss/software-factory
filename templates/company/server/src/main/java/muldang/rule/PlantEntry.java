package muldang.rule;

import java.time.LocalDate;

/** plants.csv 의 한 줄. 규칙에 맞지 않으면 만들 수 없다. */
public record PlantEntry(String name, int everyDays, LocalDate lastWatered) {
    public PlantEntry {
        PlantName.checked(name);
        new CarePlan(CareKind.WATER, everyDays, lastWatered);
    }
}
