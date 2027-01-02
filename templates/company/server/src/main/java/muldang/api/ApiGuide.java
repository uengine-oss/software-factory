package muldang.api;

import io.swagger.v3.oas.models.Components;
import io.swagger.v3.oas.models.OpenAPI;
import io.swagger.v3.oas.models.info.Info;
import io.swagger.v3.oas.models.security.SecurityRequirement;
import io.swagger.v3.oas.models.security.SecurityScheme;
import io.swagger.v3.oas.models.servers.Server;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** API 설명서의 첫머리. 나머지는 코드에서 만들어진다. */
@Configuration
class ApiGuide {
    @Bean
    OpenAPI openApi(@Value("${muldang.version}") String version) {
        return new OpenAPI()
            .info(new Info().title("물당번 기업용 API").version(version)
                .description("「내 정보」에서 API 키를 만든 뒤 Authorization: Bearer 로 보냅니다. API 키를 사용하는 프로그램에는 키를 만든 사용자와 같은 권한이 적용됩니다."))
            .servers(List.of(new Server().url("/")))
            .components(new Components().addSecuritySchemes("key",
                new SecurityScheme().type(SecurityScheme.Type.HTTP).scheme("bearer")))
            .addSecurityItem(new SecurityRequirement().addList("key"));
    }
}
