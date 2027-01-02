package muldang.rule;

/** 화분 이름의 규칙. 온라인 서비스와 함께 쓰는 plants.csv 의 약속과 같다. */
public final class PlantName {
    public static final int LONGEST = 40;

    private PlantName() {
    }

    public static String checked(String name) {
        if (name == null || name.isBlank()) {
            throw new Refused("화분 이름이 비어 있습니다. 이름을 입력해 주세요.");
        }
        // 이모지 하나도 한 글자로 센다
        if (name.codePointCount(0, name.length()) > LONGEST) {
            throw new Refused("화분 이름이 너무 깁니다. " + LONGEST + "자 이내로 줄여 주세요.");
        }
        if (name.contains("\n") || name.contains("\r")) {
            throw new Refused("화분 이름에 줄바꿈이 있습니다. 줄바꿈 없이 한 줄로 입력해 주세요.");
        }
        if ("=+-@".indexOf(name.charAt(0)) >= 0) {
            throw new Refused("화분 이름은 = + - @로 시작할 수 없습니다. 내보낸 파일을 엑셀 등에서 열면 계산식으로 인식합니다. 다른 글자로 시작해 주세요.");
        }
        return name;
    }
}
