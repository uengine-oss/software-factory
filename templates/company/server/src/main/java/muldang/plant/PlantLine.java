package muldang.plant;

/** 화면과 API 에 보이는 화분 한 줄. */
public record PlantLine(long id, String name, String building, String floor, long departmentId, String department) {
}
