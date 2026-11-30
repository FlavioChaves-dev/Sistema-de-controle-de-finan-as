# Sistema de Controle de Gastos Mensal

Projeto de **Programação Orientada a Objetos** em Python, usando o **Design Pattern Observer**.

<!-- Dica: adicione aqui um print da tela principal, por exemplo: ![Tela principal](docs/tela.png) -->

## Objetivo do projeto

Este projeto simula um sistema de controle financeiro pessoal. A pessoa registra os gastos do mês, e o sistema avisa **na hora** quando um limite está perto de estourar ou quando os gastos passam do que ela ganha.

O problema que ele resolve: normalmente só percebemos que estouramos o orçamento no fim do mês, ao olhar o extrato. Aqui o aviso aparece no momento em que o gasto é lançado, enquanto ainda dá tempo de reagir.

O sistema permite:

- Registrar gastos com descrição, valor, categoria e data
- Escolher a forma de pagamento: **Pix** ou **crédito**
- Parcelar compras no crédito: as parcelas são lançadas automaticamente nos meses seguintes
- Editar e remover gastos (uma compra parcelada inteira ou apenas uma parcela)
- Definir um **limite mensal por categoria**, com aviso ao atingir 80% e ao exceder
- Informar os **ganhos do mês** e acompanhar a situação: **Folga**, **Apertado** ou **Estourado**
- Ver o resumo **Cartão x Pix**, com a avaliação do cartão: **Bom**, **Médio** ou **Alto**
- Navegar entre os meses e ver gráfico por categoria, indicadores e barras de limite
- Guardar tudo em arquivos JSON, um por mês

## Como executar

### Requisitos

| Requisito | Detalhe |
|---|---|
| Python | 3.10 ou superior (testado no 3.12) |
| tkinter | Já vem no instalador oficial do Python para Windows e macOS. No Linux: `sudo apt install python3-tk` |
| Bibliotecas externas | **Nenhuma.** Usa somente a biblioteca padrão do Python |

> No Windows, ao instalar o Python (python.org), marque a opção **Add python.exe to PATH**.

### Passo a passo

1. Baixe ou clone o repositório e entre na pasta do projeto:

```bash
git clone <URL-DO-REPOSITORIO>
cd <NOME-DA-PASTA>
```

2. Confira que os dois arquivos estão **na mesma pasta**, com estes nomes exatos:

```
controle_gastos.py
controle_gastos_gui.py
```

3. Confira a versão do Python:

```bash
python --version
```

No Windows, se o comando não funcionar, tente `py --version`.

4. Execute a interface gráfica:

```bash
python controle_gastos_gui.py
```

Também existe uma versão simples para o terminal:

```bash
python controle_gastos.py
```

> A versão de terminal registra gastos, limites e resumo. Parcelamento, edição, ganhos e o card Cartão x Pix estão disponíveis apenas na interface gráfica.

### Primeiro uso

1. Clique em **Definir** no card *Ganhos do mês* e informe quanto você ganha.
2. Em *Limites por categoria*, escolha uma categoria e defina um limite mensal.
3. Em *Novo gasto*, preencha os dados e clique em **Adicionar gasto**. Para compras no crédito, escolha **Crédito** e o número de parcelas; informe o **valor total** da compra.
4. Use as setas **◀ ▶** ou a lista de meses no topo para trocar de mês.
5. Selecione um gasto na lista e use **Editar** ou **Remover**.

### Arquivos gerados

O programa cria estes arquivos na pasta de onde ele é executado:

| Arquivo | Conteúdo |
|---|---|
| `gastos_AAAA_MM.json` | Dados de cada mês (gastos, limites e ganhos) |
| `alertas.log` | Histórico dos alertas de limite e de situação do mês |

### Problemas comuns

| Mensagem | Solução |
|---|---|
| `Python was not found` | O Python não está instalado ou não está no PATH. Instale pelo python.org marcando *Add python.exe to PATH* |
| `No module named 'controle_gastos'` | Os dois arquivos precisam estar na mesma pasta e com o nome exato. Cuidado com nomes como `controle_gastos (1).py` |
| `No module named 'tkinter'` | No Linux, instale com `sudo apt install python3-tk` |

## Estrutura do projeto

O projeto tem dois arquivos:

| Arquivo | Conteúdo |
|---|---|
| `controle_gastos.py` | Domínio (regras de negócio), padrão Observer, persistência e versão de terminal |
| `controle_gastos_gui.py` | Interface gráfica (tkinter). Importa o domínio e acrescenta observadores próprios |

O projeto está organizado nas seguintes classes:

| Classe | Responsabilidade |
|---|---|
| `Categoria` | Enum com as categorias de gasto (Alimentação, Moradia, Transporte, Saúde, Lazer, Educação, Outros) |
| `FormaPagamento` | Enum: Pix ou Crédito |
| `Situacao` | Enum: Folga, Apertado ou Estourado |
| `NivelCartao` | Enum: Bom, Médio ou Alto |
| `Gasto` | Representa um lançamento do mês (imutável e validado) |
| `Compra` | Representa a compra informada pelo usuário e a divide em parcelas, gerando um `Gasto` por mês |
| `TipoEvento` | Enum com os tipos de evento enviados aos observadores |
| `EventoOrcamento` | Representa um evento (tipo + mensagem) |
| `Observador` | Classe base (abstrata) do padrão Observer |
| `AlertaConsole` | Observador que mostra os avisos no terminal |
| `AlertaArquivo` | Observador que grava os avisos em `alertas.log` |
| `AlertaLogGUI` | Observador que mostra os avisos, coloridos, no painel da janela |
| `AlertaPopup` | Observador que abre uma janela de aviso quando um limite é excedido ou o mês estoura |
| `ControleMensal` | Representa um mês: gastos, limites, ganhos e regras. É o **Subject** do Observer |
| `RepositorioJSON` | Salva e carrega os dados de cada mês em arquivos JSON |
| `GestorFinanceiro` | Coordena operações que atravessam vários meses (parcelas, edição, remoção e ganhos herdados) |
| `AppCLI` | Interface de linha de comando |
| `App` | Interface gráfica (tkinter) |

## Design Pattern utilizado: Observer

### O que é

O **Observer** é um padrão comportamental que cria uma relação de um para muitos: quando um objeto (o **Subject**) muda de estado, todos os objetos inscritos nele (os **Observers**) são avisados automaticamente e reagem cada um do seu jeito.

### Por que foi escolhido

Quando um gasto é lançado, vários componentes precisam reagir de formas diferentes: mostrar na tela, gravar em arquivo, abrir um aviso. Sem o padrão, o método `adicionar_gasto` teria `print`, escrita de arquivo e janela de aviso dentro dele, misturando regra de negócio com interface. Com o Observer, a regra de negócio apenas **anuncia** o evento, e quem estiver inscrito reage.

### Quem é quem

| Papel | Classe |
|---|---|
| Subject | `ControleMensal` |
| Interface do Observer | `Observador` |
| Observers concretos | `AlertaConsole`, `AlertaArquivo`, `AlertaLogGUI`, `AlertaPopup` |
| Evento | `EventoOrcamento` (com os tipos `GASTO_REGISTRADO`, `LIMITE_PROXIMO`, `LIMITE_EXCEDIDO`, `SITUACAO_FOLGA`, `SITUACAO_APERTADO`, `SITUACAO_ESTOURADO`) |

### Como funciona

**1) Inscrição.** Os observadores são registrados no Subject:

```python
controle.adicionar_observador(AlertaConsole())
controle.adicionar_observador(AlertaArquivo("alertas.log"))
```

**2) O Subject guarda a lista de inscritos e notifica todos:**

```python
def adicionar_observador(self, obs: Observador) -> None:
    if obs not in self._observadores:
        self._observadores.append(obs)

def _notificar(self, evento: EventoOrcamento) -> None:
    for obs in self._observadores:
        obs.atualizar(evento)
```

**3) Quando um gasto é lançado**, o `ControleMensal` anuncia o evento e verifica se algum limite foi atingido:

```python
def adicionar_gasto(self, gasto: Gasto) -> None:
    ...
    self._gastos.append(gasto)
    self._notificar(EventoOrcamento(TipoEvento.GASTO_REGISTRADO, "..."))
    self._verificar_limites(gasto.categoria)
    self.verificar_situacao()
```

**4) Cada observador reage do seu jeito.** Exemplo de um observador da interface gráfica:

```python
class AlertaPopup(Observador):
    TITULOS = {
        TipoEvento.LIMITE_EXCEDIDO: "Limite excedido",
        TipoEvento.SITUACAO_ESTOURADO: "Orçamento estourado",
    }

    def atualizar(self, evento: EventoOrcamento) -> None:
        titulo = self.TITULOS.get(evento.tipo)
        if titulo:
            messagebox.showwarning(titulo, evento.mensagem)
```

Exemplo de saída no terminal, com limite de Lazer = R$ 200 e três gastos (90, 80 e 50):

```
✔ Gasto registrado: Cinema (R$ 90,00) em Lazer.
✔ Gasto registrado: Show (R$ 80,00) em Lazer.
⚠ Lazer: 85% do limite de R$ 200,00 já utilizado.
✔ Gasto registrado: Bar (R$ 50,00) em Lazer.
⛔ Lazer: limite de R$ 200,00 EXCEDIDO (gasto atual R$ 220,00).
```

### Vantagem demonstrada no projeto

A interface gráfica foi criada **sem alterar** a classe `ControleMensal`. Foram escritas apenas novas classes que herdam de `Observador` e são inscritas no Subject. Isso é o princípio **Aberto/Fechado**: aberto para extensão, fechado para modificação.

## Regras de negócio

- **Limite por categoria:** aviso ao atingir **80%** do limite e novo aviso ao **excedê-lo**.
- **Situação do mês** (gastos do mês comparados aos ganhos):
  - até 70% dos ganhos: **Folga**
  - de 70% até 100%: **Apertado**
  - acima de 100%: **Estourado**
  
  O aviso só é enviado quando a situação **muda de faixa**, para não repetir o alerta a cada gasto.
- **Cartão de crédito** (parcelas do mês comparadas aos ganhos):
  - até 30% dos ganhos: **Bom**
  - de 30% até 50%: **Médio**
  - acima de 50%: **Alto**
- **Parcelamento:** informa-se o valor total da compra, que é dividido pelo número de parcelas. A última parcela absorve os centavos de diferença, e a primeira cai no mês da compra.
- **Ganhos:** os meses seguintes repetem o último valor definido, até que seja alterado.
- Cada mês é independente e só aceita gastos com data dentro dele.

## Pilares de POO utilizados

### 1. Encapsulamento

Os atributos de `ControleMensal` são internos (começam com `_`) e o acesso de fora é por propriedades somente leitura. A propriedade `gastos` devolve uma **cópia**, então ninguém altera a lista interna sem passar pelas regras da classe.

```python
class ControleMensal:
    def __init__(self, mes: int, ano: int) -> None:
        ...
        self._gastos: list[Gasto] = []
        self._limites: dict[Categoria, Decimal] = {}
        self._observadores: list[Observador] = []

    @property
    def gastos(self) -> tuple[Gasto, ...]:
        return tuple(self._gastos)
```

### 2. Abstração

`Observador` é uma classe abstrata: define **o que** todo observador deve fazer (`atualizar`), sem dizer **como**. Ela não pode ser instanciada.

```python
class Observador(ABC):
    @abstractmethod
    def atualizar(self, evento: EventoOrcamento) -> None:
        ...
```

### 3. Herança

Todos os tipos de alerta herdam de `Observador` e implementam `atualizar` do seu jeito:

```python
class AlertaConsole(Observador):
    def atualizar(self, evento: EventoOrcamento) -> None:
        print(f"  {self.ICONES[evento.tipo]} {evento.mensagem}")

class AlertaArquivo(Observador):
    ...

class AlertaLogGUI(Observador):   # interface gráfica
    ...

class AlertaPopup(Observador):    # interface gráfica
    ...
```

### 4. Polimorfismo

O `ControleMensal` chama `obs.atualizar(evento)` sem saber se o objeto é um console, um arquivo, um painel ou uma janela de aviso. O mesmo comando produz comportamentos diferentes conforme a classe do objeto:

```python
def _notificar(self, evento: EventoOrcamento) -> None:
    for obs in self._observadores:
        obs.atualizar(evento)
```

### 5. Composição e agregação

`ControleMensal` **tem** uma lista de `Gasto` e uma lista de `Observador`; os dois são criados fora e entregues ao controle (agregação). Um `Gasto` **tem** uma `Categoria` e uma `FormaPagamento`. Já `Compra` **gera** vários `Gasto`, um por mês:

```python
def gerar_gastos(self, compra_id: str | None = None) -> list[Gasto]:
    ...
    return [
        Gasto(self.descricao, valor_da_parcela, self.categoria,
              somar_meses(self.data, k), self.forma_pagamento, k + 1, n, cid)
        for k in range(n)
    ]
```

### 6. Objetos imutáveis e validação

`Gasto` é um `dataclass(frozen=True)`: depois de criado, não pode ser alterado. A validação roda na criação, então não existe `Gasto` inválido no sistema:

```python
@dataclass(frozen=True)
class Gasto:
    descricao: str
    valor: Decimal
    categoria: Categoria
    data: date
    forma_pagamento: FormaPagamento = FormaPagamento.PIX
    parcela: int = 1
    total_parcelas: int = 1
    compra_id: str = ""

    def __post_init__(self) -> None:
        if not self.descricao.strip():
            raise ValueError("A descrição não pode ser vazia.")
        if self.valor <= 0:
            raise ValueError("O valor do gasto deve ser maior que zero.")
        ...
```

## Outras decisões técnicas

- **`Decimal` em vez de `float`:** dinheiro exige precisão exata (`0.1 + 0.2` em float não dá exatamente `0.3`).
- **Enums** (`Categoria`, `FormaPagamento`, `Situacao`...): conjuntos fechados de valores, sem risco de erro de digitação.
- **Separação em camadas:** a interface (`App`, `AppCLI`) não contém regras de negócio, e o domínio (`ControleMensal`, `Gasto`) não conhece a interface.
- **Persistência isolada** em `RepositorioJSON`: trocar o JSON por um banco de dados não exige mexer nas regras.
- **Compatibilidade:** arquivos salvos em versões anteriores (sem pagamento e ganhos) continuam abrindo normalmente.
- **Type hints** em todo o código, para documentar e facilitar a manutenção.

## Diagrama de classes

```mermaid
classDiagram
    class Categoria {
        <<enum>>
    }
    class FormaPagamento {
        <<enum>>
    }
    class Situacao {
        <<enum>>
    }
    class NivelCartao {
        <<enum>>
    }
    class TipoEvento {
        <<enum>>
    }
    class Gasto {
        +descricao : str
        +valor : Decimal
        +categoria : Categoria
        +data : date
        +forma_pagamento : FormaPagamento
        +parcela : int
        +total_parcelas : int
        +compra_id : str
    }
    class Compra {
        +valor_total : Decimal
        +parcelas : int
        +gerar_gastos() list
    }
    class EventoOrcamento {
        +tipo : TipoEvento
        +mensagem : str
    }
    class Observador {
        <<abstract>>
        +atualizar(evento)*
    }
    class AlertaConsole
    class AlertaArquivo
    class AlertaLogGUI
    class AlertaPopup
    class ControleMensal {
        -mes : int
        -ano : int
        -gastos : list
        -limites : dict
        -renda : Decimal
        -observadores : list
        +adicionar_observador(obs)
        +remover_observador(obs)
        +definir_limite(categoria, valor)
        +definir_renda(valor)
        +adicionar_gasto(gasto)
        +remover_gasto(indice)
        +situacao() Situacao
        +nivel_cartao() NivelCartao
        -_verificar_limites(categoria)
        -_notificar(evento)
    }
    class GestorFinanceiro {
        +registrar(compra)
        +substituir(gasto, compra)
        +remover(gasto, apenas_esta)
        +renda_herdada(mes, ano)
        +credito_nos_proximos_meses(mes, ano)
    }
    class RepositorioJSON {
        +salvar(controle)
        +carregar(mes, ano)
    }
    class AppCLI
    class App

    Observador <|-- AlertaConsole
    Observador <|-- AlertaArquivo
    Observador <|-- AlertaLogGUI
    Observador <|-- AlertaPopup
    ControleMensal "1" o-- "*" Gasto
    ControleMensal "1" o-- "*" Observador : notifica
    ControleMensal ..> EventoOrcamento : cria
    EventoOrcamento --> TipoEvento
    Compra ..> Gasto : gera uma parcela por mês
    Gasto --> Categoria
    Gasto --> FormaPagamento
    ControleMensal ..> Situacao
    ControleMensal ..> NivelCartao
    GestorFinanceiro ..> Compra
    GestorFinanceiro --> RepositorioJSON
    RepositorioJSON ..> ControleMensal : persiste
    App --> GestorFinanceiro
    App ..> AlertaLogGUI : inscreve
    App ..> AlertaPopup : inscreve
    AppCLI --> ControleMensal
```

## Requisitos do trabalho

| Requisito pedido | Como foi atendido |
|---|---|
| Escolher um problema | Controle de gastos mensal, com avisos de limite e comparação com os ganhos |
| Resolver com Programação Orientada a Objetos | Encapsulamento, abstração, herança, polimorfismo e composição (seção *Pilares de POO utilizados*) |
| Utilizar 1 Design Pattern à escolha do grupo | **Observer** (seção *Design Pattern utilizado: Observer*) |
| Explicação | Este README |
| Diagrama de classes | Seção *Diagrama de classes* |

## Melhorias futuras

- Trocar o armazenamento em JSON por um banco de dados (SQLite)
- Categorias personalizadas pelo usuário
- Exportar o relatório do mês para CSV ou PDF
- Testes automatizados (o Observer permite usar um "observador falso" para conferir os eventos recebidos)
- Isolar falhas de um observador para que um erro não impeça os demais de serem notificados
- Levar parcelamento, edição e ganhos também para a versão de terminal

## Autores

- Nome do aluno 1
- Nome do aluno 2
