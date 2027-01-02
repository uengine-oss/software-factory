package muldang.api;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import java.util.List;
import muldang.plant.PlanLine;
import muldang.plant.PlantBook;
import muldang.plant.PlantLine;
import muldang.rule.Actor;
import muldang.rule.CarePlan;
import muldang.security.Me;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/plants")
@Tag(name = "화분")
class PlantApi {
    private final PlantBook book;

    PlantApi(PlantBook book) {
        this.book = book;
    }

    record NewPlant(@NotBlank String name, @NotNull Long buildingId, @NotBlank @Size(max = 20) String floor, @NotNull Long departmentId,
                    @Min(1) @Max(CarePlan.LONGEST_DAYS) Integer waterEveryDays, LocalDate lastWatered) {
    }

    record Created(long id) {
    }

    @GetMapping
    @Operation(summary = "화분 목록", description = "관리자가 아닌 사용자는 소속 부서의 화분만 조회할 수 있습니다.")
    Rows<PlantLine> list(@Me Actor me, @RequestParam(required = false) Long departmentId, @RequestParam(required = false) Long buildingId,
                         @RequestParam(defaultValue = "") String q, @RequestParam(defaultValue = "1") int page) {
        return Rows.of(book.find(me, departmentId, buildingId, q, PageRequest.of(Math.max(0, page - 1), Rows.MOST)));
    }

    @GetMapping("/{id}/plans")
    @Operation(summary = "화분의 관리 계획", description = "관리 계획은 화분마다 할 일의 주기와 기본 담당자를 정한 것입니다. 작업을 지시할 때는 이 응답의 id 값을 요청의 planId 값으로 사용합니다.")
    List<PlanLine> plans(@Me Actor me, @PathVariable long id) {
        return book.plansOf(me, id);
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    @Operation(summary = "화분 등록")
    Created add(@Me Actor me, @Valid @RequestBody NewPlant plant) {
        return new Created(book.add(me, plant.name(), plant.buildingId(), plant.floor(), plant.departmentId(),
            plant.waterEveryDays(), plant.lastWatered()).getId());
    }

    @GetMapping(path = "/export", produces = "text/csv")
    @Operation(summary = "부서의 화분을 plants.csv 로 내보내기", description = "물 주기 계획이 없는 화분은 내보내지 않습니다. 제외한 화분 수는 응답 헤더 X-Left-Out 에 표시됩니다.")
    ResponseEntity<byte[]> export(@Me Actor me, @RequestParam(required = false) Long departmentId) {
        PlantBook.Export export = book.exportCsv(me, departmentId);
        return ResponseEntity.ok().header("X-Left-Out", String.valueOf(export.leftOut()))
            .body(export.csv().getBytes(StandardCharsets.UTF_8));
    }
}
