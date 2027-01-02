package muldang.web;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import muldang.org.Organization;
import muldang.plant.Plant;
import muldang.plant.PlantBook;
import muldang.rule.Actor;
import muldang.rule.CareKind;
import muldang.rule.Refused;
import muldang.security.Me;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

/** 화분의 목록 · 한 그루와 관리 계획 · 파일로 가져오고 내보내기. */
@Controller
class PlantPages {
    private static final int LARGEST_FILE = 200_000;
    private final PlantBook book;
    private final Organization organization;

    PlantPages(PlantBook book, Organization organization) {
        this.book = book;
        this.organization = organization;
    }

    /** 화분이 놓인 곳과 맡은 부서. 더하기와 가져오기가 함께 쓴다. */
    record Place(@NotNull(message = "건물을 골라 주세요.") Long building,
                 @NotBlank(message = "층을 적어 주세요.") @Size(max = 20, message = "층은 20자까지입니다.") String floor,
                 @NotNull(message = "부서를 골라 주세요.") Long department) {
    }

    record NewPlant(@NotBlank(message = "화분 이름을 적어 주세요.") String name,
                    @Min(value = 1, message = "주기는 1일부터입니다.") @Max(value = 365, message = "주기는 365일까지입니다.") Integer everyDays,
                    LocalDate lastWatered) {
    }

    @GetMapping("/plants")
    String list(@Me Actor me, @RequestParam(required = false) Long department, @RequestParam(required = false) Long building,
                @RequestParam(defaultValue = "") String q, @RequestParam(defaultValue = "1") int page, Model model) {
        model.addAttribute("plants", book.find(me, department, building, q, PageRequest.of(Math.max(0, page - 1), WorkPages.ROWS)));
        model.addAttribute("department", department);
        model.addAttribute("building", building);
        model.addAttribute("q", q);
        model.addAttribute("departments", organization.departmentsFor(me));
        model.addAttribute("buildings", organization.buildings());
        model.addAttribute("leftOut", book.withoutWater(me, department));
        model.addAttribute("canExport", me.scope(department) != null);
        return "plants";
    }

    @PostMapping("/plants")
    String add(@Me Actor me, @Valid NewPlant plant, @Valid Place place, RedirectAttributes flash) {
        Plant added = book.add(me, plant.name(), place.building(), place.floor(), place.department(), plant.everyDays(), plant.lastWatered());
        flash.addFlashAttribute("done", "「" + added.getName() + "」 화분을 더했습니다.");
        return "redirect:/plants/" + added.getId();
    }

    @GetMapping("/plants/{id}")
    String one(@Me Actor me, @PathVariable long id, Model model) {
        Plant plant = book.get(me, id);
        long department = plant.getDepartment().getId();
        model.addAttribute("plant", plant);
        model.addAttribute("plans", book.plansOf(me, id));
        model.addAttribute("kinds", CareKind.values());
        model.addAttribute("manages", me.manages(department));
        model.addAttribute("workers", organization.workersFor(me, department));
        return "plant-one";
    }

    @PostMapping("/plants/{id}/plans")
    String setPlan(@Me Actor me, @PathVariable long id, @RequestParam CareKind kind, @RequestParam int everyDays,
                   @RequestParam(required = false) Long worker, RedirectAttributes flash) {
        book.setPlan(me, id, kind, everyDays, worker);
        flash.addFlashAttribute("done", kind.title() + " 계획을 정했습니다.");
        return "redirect:/plants/" + id;
    }

    @PostMapping("/plants/{id}/retire")
    String retire(@Me Actor me, @PathVariable long id, RedirectAttributes flash) {
        book.retire(me, id);
        flash.addFlashAttribute("done", "화분을 목록에서 뺐습니다. 지난 작업 기록은 남아 있습니다.");
        return "redirect:/plants";
    }

    @PostMapping("/plants/import")
    String importCsv(@Me Actor me, @RequestParam MultipartFile file, @Valid Place place, RedirectAttributes flash) throws IOException {
        if (file.getSize() > LARGEST_FILE) {
            throw new Refused("화분 목록으로 보기에는 파일이 너무 큽니다.");
        }
        int count = book.importCsv(me, file.getBytes(), place.building(), place.floor(), place.department());
        flash.addFlashAttribute("done", "화분 " + count + "개를 가져왔습니다.");
        return "redirect:/plants";
    }

    @GetMapping("/plants.csv")
    ResponseEntity<byte[]> exportCsv(@Me Actor me, @RequestParam(required = false) Long department) {
        return csvFile("plants.csv", book.exportCsv(me, department).csv());
    }

    static ResponseEntity<byte[]> csvFile(String name, String text) {
        return ResponseEntity.ok().contentType(new MediaType("text", "csv", StandardCharsets.UTF_8))
            .header(HttpHeaders.CONTENT_DISPOSITION, ContentDisposition.attachment().filename(name).build().toString())
            .body(text.getBytes(StandardCharsets.UTF_8));
    }
}
