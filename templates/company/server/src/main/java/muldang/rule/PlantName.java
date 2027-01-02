package muldang.rule;

/** 화분 이름의 규칙. 온라인 서비스와 함께 쓰는 plants.csv 의 약속과 같다. */
public final class PlantName {
    public static final int LONGEST = 40;

    private PlantName() {
    }

    public static String checked(String name) {
        if (name == null || name.isBlank()) {
            throw new Refused("화분 이름이 비어 있습니다.");
        }
        // 이모지 하나도 한 글자로 센다
        if (name.codePointCount(0, name.length()) > LONGEST) {
            throw new Refused("화분 이름은 " + LONGEST + "자까지입니다.");
        }
        if (name.contains("\n") || name.contains("\r")) {
            throw new Refused("화분 이름에는 줄바꿈을 넣을 수 없습니다.");
        }
        if ("=+-@".indexOf(name.charAt(0)) >= 0) {
            throw new Refused("화분 이름은 = + - @ 로 시작할 수 없습니다. 표 계산 프로그램이 수식으로 읽습니다.");
        }
        return name;
    }
}
