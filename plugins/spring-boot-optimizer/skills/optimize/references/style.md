# Preferred way of writing

When fixing or writing new code, bring it to the forms below. No mass style refactoring outside the task's scope.

## Structure: hexagonal (ports & adapters)
```
adapter/in/web            controller (+ interface *Api holding the OpenAPI annotations)
adapter/in/messaging      Kafka listener
adapter/out/persistence   entity/ (*Entity), repository/ (*Repository), *Adapter
adapter/out/external      *FeignClient / WebClient, *Dto of the external system, *Adapter
application/port/in       *UseCase
application/port/out      *Port / *Store
application/service       use case implementations
application/dto           *Command, *Query, *Response
domain/model, domain/exception
```
- `domain` imports no Spring, JPA or web. `application` reaches outside only through ports.
- A small record that belongs to a port may be nested in the port interface.
- Thin controllers: validate, call the use case, map the response. No business logic.

## Java
- **Constructor injection**: `final` fields + `@RequiredArgsConstructor`; an explicit constructor when `@Qualifier`/`@Value` is needed. No `@Autowired` field, no `@Value` on a field.
- **Record** for DTOs, commands/queries, value objects, responses. No `@Data`. JPA entities use `@Getter @Setter @Builder @NoArgsConstructor @AllArgsConstructor` (no `@Data` on an entity: equals/hashCode/toString with lazy relations).
- `Optional` for a result that may be absent at a port; do not use `Optional` as a field or a parameter.
- Streams end with `.toList()`; `List.of`/`Map.of`; arrow-form `switch`; text blocks for long JPQL.
- Status/type is an **enum**, parsed at the boundary.
- Named constants for repeated literals, business time zones, page sizes.
- Business exceptions are unchecked, placed in `domain/exception`, carry an error code; map them to HTTP in `@RestControllerAdvice`.
- Logging: `@Slf4j`, `{}` placeholders, no string concatenation; errors with the exception as the last argument.
- Import class by class, no wildcard.

## Comments
- Javadoc for public classes and methods of a port/service: say **why** and the business constraints.
- `//` comments are plain prose, no code tokens, no `;` at the end of a line (see `sonar.md`).
- No dead code, no TODO without a specific person/task.

## Commit
- `feat(scope): ...`, `fix(scope): ...`, `refactor(scope): ...`, `test(scope): ...`.
