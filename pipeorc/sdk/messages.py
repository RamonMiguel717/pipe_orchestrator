"""Catálogo de mensagens do SDK em pt-BR (DoD D5). Só biblioteca padrão."""

OPAQUE_RESULT = (
    "O resultado de '{step}' não pode ser usado com {what} no corpo da pipeline: ele só existe quando a "
    "pipeline roda. Mova essa lógica para dentro de um passo, ou use @branch para decidir caminhos."
)
OPAQUE_PARAM = (
    "O parâmetro '{param}' da pipeline não pode ser usado com {what} no corpo da pipeline: o valor só é "
    "conhecido na execução. Passe-o para um passo e use-o lá dentro."
)
UNKNOWN_OPTION = "@{tag}: opção(ões) desconhecida(s) {unknown}. Aceitas: {accepted}"
RESERVED_PARAM = "@{tag} {fn}: o parâmetro '{param}' é reservado pelo sistema; renomeie-o"
WAIT_FOR_TYPE = "passo '{step}': wait_for= espera o resultado de outro passo, recebeu {got}"
SIGNATURE_MISMATCH = "passo '{step}': chamada não bate com a assinatura da função ({detail})"
NOT_SERIALIZABLE = (
    "passo '{step}': o argumento '{param}' recebeu {got}, que não é serializável. "
    "Passe valores simples (texto, número, lista, dicionário), o resultado de outro passo "
    "ou um parâmetro da pipeline."
)
DOCKER_AND_EXECUTOR = "passo '{step}': use 'docker=' OU 'executor=', não os dois"
DOCKER_IMAGE = "passo '{step}': docker= espera o nome de uma imagem, ex.: docker='python:3.12-slim'"
EXECUTOR_NO_IMAGE = "passo '{step}': executor docker sem 'image'"
EXECUTOR_INVALID = (
    "passo '{step}': executor inválido {got!r} (use 'local' ou {{'kind': 'docker', 'image': '...'}})"
)
CONTAINER_NEEDS = (
    "@container {fn}: informe image= e command= (ex.: @container(image='alpine', command='echo oi'))"
)
NO_PIPELINE_TAG = "'{fn}' não tem @pipeline"
PIPELINE_PARAM_NO_DEFAULT = (
    "pipeline '{pipeline}': parâmetros {params} precisam de valor padrão (eles viram parâmetros da pipeline)"
)
PIPELINE_EMPTY = "pipeline '{pipeline}' não chama nenhum passo com tag"
PIPELINE_NAME_INVALID = "Nome de pipeline inválido: {name!r} (use letras, números, '_' ou '-')"
STEP_NAME_INVALID = "passo '{step}': name= inválido (use letras, números e '_', começando por letra)"
RETRIES_INVALID = "passo '{step}': retries= deve ser um inteiro >= 0"
TIMEOUT_INVALID = "passo '{step}': timeout= deve ser um inteiro de segundos >= 1"
PARAMS_INVALID = "passo '{step}': params= deve ser um dicionário com valores serializáveis"
WAIT_OPTION_INVALID = "passo '{step}': {option}= deve ser um inteiro de segundos >= 1"
WAIT_MAX_LT_INTERVAL = "passo '{step}': max_wait= precisa ser maior ou igual a interval="
BRANCH_OPTION_INVALID = (
    "passo '{step}': {option}= espera o nome de um passo ou uma lista de nomes (ex.: on_true='carregar')"
)
PLUGIN_PREFIX_MISSING = (
    "nenhum tipo de ação instalado com o prefixo '{prefix}'. Instale o plugin "
    "(ex.: pipx inject pipeorc <pacote>) no mesmo Python que registra a pipeline."
)
PLUGIN_TYPE_MISSING = "o plugin '{prefix}' não tem o tipo '{name}'. Tipos instalados: {available}"

WARN_UNTAGGED_CALL = (
    "pipeline '{pipeline}': a chamada a '{name}' (linha {line}) é a uma função sem tag; "
    "ela roda no momento do "
    "registro, não na execução. Marque-a com @step ou mova-a para dentro de um passo."
)
WARN_ISOLATED_STEP = (
    "pipeline '{pipeline}': o passo '{step}' não recebe dados de ninguém, não entrega dados a ninguém "
    "e não tem "
    "wait_for; ele rodará no início, em paralelo com tudo. Se a ordem importa, use wait_for=."
)
