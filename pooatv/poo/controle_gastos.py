"""
Controle de Gastos Mensal - POO + Design Pattern OBSERVER
==========================================================

PROBLEMA
    Pessoas gastam sem perceber que estouraram o orçamento do mês. O programa
    registra os gastos por categoria e AVISA automaticamente quando um limite
    está próximo ou foi excedido.

DESIGN PATTERN: Observer (comportamental)
    - Subject  : ControleMensal  -> ao registrar um gasto, notifica os observadores
    - Observer : Observador (ABC) -> contrato com o método atualizar(evento)
    - Concretos: AlertaConsole, AlertaArquivo -> reagem ao evento do seu jeito
    Vantagem: novos tipos de alerta (e-mail, WhatsApp...) são criados sem
    alterar a classe ControleMensal (princípio Aberto/Fechado).

DIAGRAMA DE CLASSES (Mermaid)

    classDiagram
        class Categoria { <<enum>> }
        class FormaPagamento { <<enum>> }
        class Situacao { <<enum>> }
        class NivelCartao { <<enum>> }
        class TipoEvento { <<enum>> }
        class Gasto {
            +descricao: str
            +valor: Decimal
            +categoria: Categoria
            +data: date
            +forma_pagamento: FormaPagamento
            +parcela: int
            +total_parcelas: int
            +compra_id: str
        }
        class Compra {
            +valor_total: Decimal
            +parcelas: int
            +gerar_gastos() list~Gasto~
        }
        class EventoOrcamento {
            +tipo: TipoEvento
            +mensagem: str
        }
        class Observador {
            <<abstract>>
            +atualizar(evento)*
        }
        class AlertaConsole
        class AlertaArquivo
        class ControleMensal {
            -renda: Decimal
            -gastos: list~Gasto~
            -limites: dict
            -observadores: list~Observador~
            +adicionar_observador(obs)
            +remover_observador(obs)
            +definir_limite(categoria, valor)
            +definir_renda(valor)
            +adicionar_gasto(gasto)
            +remover_gasto(indice)
            +situacao() Situacao
            +total_por_forma() dict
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
        Observador <|-- AlertaConsole
        Observador <|-- AlertaArquivo
        ControleMensal "1" o-- "*" Gasto
        ControleMensal "1" o-- "*" Observador : notifica
        ControleMensal ..> EventoOrcamento : cria
        Compra ..> Gasto : gera uma parcela por mês
        Gasto --> Categoria
        Gasto --> FormaPagamento
        GestorFinanceiro ..> Compra
        GestorFinanceiro --> RepositorioJSON
        RepositorioJSON ..> ControleMensal : persiste
"""

from __future__ import annotations

import calendar
import json
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, InvalidOperation
from enum import Enum
from pathlib import Path

# ----------------------------------------------------------------------------
# Utilitários
# ----------------------------------------------------------------------------

LIMIAR_ALERTA = Decimal("0.80")  # avisa ao atingir 80% do limite de uma categoria
LIMIAR_FOLGA = Decimal("0.70")   # gastar até 70% dos ganhos = folga
LIMIAR_CARTAO_BOM = Decimal("0.30")    # cartão até 30% dos ganhos = bom
LIMIAR_CARTAO_MEDIO = Decimal("0.50")  # até 50% = médio; acima = alto
MAX_PARCELAS = 24
CENTAVOS = Decimal("0.01")


def moeda(valor: Decimal) -> str:
    """Formata no padrão brasileiro: R$ 1.234,56"""
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def somar_meses(dia: date, meses: int) -> date:
    """Soma (ou subtrai) meses mantendo o dia; em meses curtos usa o último dia."""
    posicao = dia.month - 1 + meses
    ano, mes = dia.year + posicao // 12, posicao % 12 + 1
    return date(ano, mes, min(dia.day, calendar.monthrange(ano, mes)[1]))


# ----------------------------------------------------------------------------
# Modelo de domínio
# ----------------------------------------------------------------------------

class Categoria(Enum):
    ALIMENTACAO = "Alimentação"
    MORADIA = "Moradia"
    TRANSPORTE = "Transporte"
    SAUDE = "Saúde"
    LAZER = "Lazer"
    EDUCACAO = "Educação"
    OUTROS = "Outros"


class FormaPagamento(Enum):
    PIX = "Pix"
    CREDITO = "Crédito"


class Situacao(Enum):
    """Como estão os gastos do mês em relação aos ganhos."""
    FOLGA = "Folga"
    APERTADO = "Apertado"
    ESTOURADO = "Estourado"


class NivelCartao(Enum):
    """Quanto da renda do mês está comprometido com o cartão de crédito."""
    BOM = "Bom"
    MEDIO = "Médio"
    ALTO = "Alto"


@dataclass(frozen=True)
class Gasto:
    """Um lançamento do mês (imutável). Compra parcelada = um Gasto por mês."""
    descricao: str
    valor: Decimal
    categoria: Categoria
    data: date
    forma_pagamento: FormaPagamento = FormaPagamento.PIX
    parcela: int = 1
    total_parcelas: int = 1
    compra_id: str = ""  # liga as parcelas de uma mesma compra

    def __post_init__(self) -> None:
        if not self.descricao.strip():
            raise ValueError("A descrição não pode ser vazia.")
        if self.valor <= 0:
            raise ValueError("O valor do gasto deve ser maior que zero.")
        if not 1 <= self.total_parcelas <= MAX_PARCELAS:
            raise ValueError(f"O número de parcelas deve estar entre 1 e {MAX_PARCELAS}.")
        if not 1 <= self.parcela <= self.total_parcelas:
            raise ValueError("Número da parcela inválido.")
        if self.forma_pagamento is FormaPagamento.PIX and self.total_parcelas != 1:
            raise ValueError("Pix não pode ser parcelado.")

    @property
    def titulo(self) -> str:
        if self.total_parcelas > 1:
            return f"{self.descricao} ({self.parcela}/{self.total_parcelas})"
        return self.descricao

    @property
    def pagamento_resumo(self) -> str:
        if self.forma_pagamento is FormaPagamento.PIX:
            return "Pix"
        if self.total_parcelas > 1:
            return f"Crédito {self.parcela}/{self.total_parcelas}"
        return "Crédito"

    def to_dict(self) -> dict:
        return {
            "descricao": self.descricao,
            "valor": str(self.valor),
            "categoria": self.categoria.name,
            "data": self.data.isoformat(),
            "forma_pagamento": self.forma_pagamento.name,
            "parcela": self.parcela,
            "total_parcelas": self.total_parcelas,
            "compra_id": self.compra_id,
        }

    @classmethod
    def from_dict(cls, dados: dict) -> Gasto:
        # .get(...) mantém compatível com arquivos salvos antes do crédito existir
        return cls(
            descricao=dados["descricao"],
            valor=Decimal(dados["valor"]),
            categoria=Categoria[dados["categoria"]],
            data=date.fromisoformat(dados["data"]),
            forma_pagamento=FormaPagamento[dados.get("forma_pagamento", "PIX")],
            parcela=int(dados.get("parcela", 1)),
            total_parcelas=int(dados.get("total_parcelas", 1)),
            compra_id=dados.get("compra_id", ""),
        )


@dataclass(frozen=True)
class Compra:
    """O que a pessoa informa: uma compra à vista (Pix) ou parcelada no crédito."""
    descricao: str
    valor_total: Decimal
    categoria: Categoria
    data: date
    forma_pagamento: FormaPagamento = FormaPagamento.PIX
    parcelas: int = 1

    def gerar_gastos(self, compra_id: str | None = None) -> list[Gasto]:
        """Divide a compra em um Gasto por mês; a 1ª parcela cai no mês da compra."""
        n = self.parcelas if self.forma_pagamento is FormaPagamento.CREDITO else 1
        if not 1 <= n <= MAX_PARCELAS:
            raise ValueError(f"O número de parcelas deve estar entre 1 e {MAX_PARCELAS}.")
        total = self.valor_total.quantize(CENTAVOS, rounding=ROUND_HALF_UP)
        if total <= 0:
            raise ValueError("O valor do gasto deve ser maior que zero.")
        base = (total / n).quantize(CENTAVOS, rounding=ROUND_DOWN)
        if base <= 0:
            raise ValueError(f"Valor muito baixo para dividir em {n} parcelas.")
        cid = compra_id or uuid.uuid4().hex[:8]
        return [
            Gasto(self.descricao,
                  base if k < n - 1 else total - base * (n - 1),  # a última absorve os centavos
                  self.categoria, somar_meses(self.data, k),
                  self.forma_pagamento, k + 1, n, cid)
            for k in range(n)
        ]


# ----------------------------------------------------------------------------
# Padrão Observer - eventos e observadores
# ----------------------------------------------------------------------------

class TipoEvento(Enum):
    GASTO_REGISTRADO = "gasto_registrado"
    LIMITE_PROXIMO = "limite_proximo"
    LIMITE_EXCEDIDO = "limite_excedido"
    SITUACAO_FOLGA = "situacao_folga"
    SITUACAO_APERTADO = "situacao_apertado"
    SITUACAO_ESTOURADO = "situacao_estourado"


TIPOS_SITUACAO = {
    Situacao.FOLGA: TipoEvento.SITUACAO_FOLGA,
    Situacao.APERTADO: TipoEvento.SITUACAO_APERTADO,
    Situacao.ESTOURADO: TipoEvento.SITUACAO_ESTOURADO,
}


@dataclass(frozen=True)
class EventoOrcamento:
    tipo: TipoEvento
    mensagem: str


class Observador(ABC):
    """Interface que todo observador precisa implementar."""

    @abstractmethod
    def atualizar(self, evento: EventoOrcamento) -> None:
        ...


class AlertaConsole(Observador):
    """Mostra os alertas no terminal."""

    ICONES = {
        TipoEvento.GASTO_REGISTRADO: "✔",
        TipoEvento.LIMITE_PROXIMO: "⚠",
        TipoEvento.LIMITE_EXCEDIDO: "⛔",
        TipoEvento.SITUACAO_FOLGA: "✔",
        TipoEvento.SITUACAO_APERTADO: "⚠",
        TipoEvento.SITUACAO_ESTOURADO: "⛔",
    }

    def atualizar(self, evento: EventoOrcamento) -> None:
        print(f"  {self.ICONES[evento.tipo]} {evento.mensagem}")


class AlertaArquivo(Observador):
    """Grava somente os alertas de limite em um arquivo de log."""

    def __init__(self, caminho: str | Path = "alertas.log") -> None:
        self._caminho = Path(caminho)

    def atualizar(self, evento: EventoOrcamento) -> None:
        if evento.tipo is TipoEvento.GASTO_REGISTRADO:
            return
        agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._caminho.open("a", encoding="utf-8") as arq:
            arq.write(f"[{agora}] {evento.tipo.value}: {evento.mensagem}\n")


# ----------------------------------------------------------------------------
# Subject do Observer: o controle mensal
# ----------------------------------------------------------------------------

class ControleMensal:
    """Gerencia os gastos de um mês e notifica observadores sobre limites."""

    def __init__(self, mes: int, ano: int) -> None:
        if not 1 <= mes <= 12:
            raise ValueError("Mês deve estar entre 1 e 12.")
        self._mes = mes
        self._ano = ano
        self._gastos: list[Gasto] = []
        self._limites: dict[Categoria, Decimal] = {}
        self._observadores: list[Observador] = []
        self._renda: Decimal | None = None
        self._situacao: Situacao | None = None

    # -- propriedades -------------------------------------------------------
    @property
    def mes(self) -> int:
        return self._mes

    @property
    def ano(self) -> int:
        return self._ano

    @property
    def gastos(self) -> tuple[Gasto, ...]:
        return tuple(self._gastos)

    @property
    def limites(self) -> dict[Categoria, Decimal]:
        return dict(self._limites)

    @property
    def renda(self) -> Decimal | None:
        return self._renda

    # -- Observer: gerenciamento de inscritos -------------------------------
    def adicionar_observador(self, obs: Observador) -> None:
        if obs not in self._observadores:
            self._observadores.append(obs)

    def remover_observador(self, obs: Observador) -> None:
        if obs in self._observadores:
            self._observadores.remove(obs)

    def _notificar(self, evento: EventoOrcamento) -> None:
        for obs in self._observadores:
            obs.atualizar(evento)

    # -- regras de negócio --------------------------------------------------
    def definir_limite(self, categoria: Categoria, valor: Decimal) -> None:
        if valor <= 0:
            raise ValueError("O limite deve ser maior que zero.")
        self._limites[categoria] = valor

    def definir_renda(self, valor: Decimal | None, notificar: bool = True) -> None:
        if valor is not None and valor <= 0:
            raise ValueError("Os ganhos devem ser maiores que zero.")
        self._renda = valor
        if notificar:
            self.verificar_situacao()
        else:
            self._situacao = self.situacao()

    def saldo(self) -> Decimal | None:
        return None if self._renda is None else self._renda - self.total()

    def situacao(self) -> Situacao | None:
        """Folga (até 70% dos ganhos), Apertado (até 100%) ou Estourado (acima)."""
        if self._renda is None:
            return None
        uso = self.total() / self._renda
        if uso > 1:
            return Situacao.ESTOURADO
        return Situacao.APERTADO if uso > LIMIAR_FOLGA else Situacao.FOLGA

    def mensagem_situacao(self) -> str | None:
        situacao = self.situacao()
        if situacao is None:
            return None
        total, renda = self.total(), self._renda
        pct = total / renda * 100
        if situacao is Situacao.ESTOURADO:
            return (f"Estourado: você gastou {moeda(total - renda)} a mais do que ganha "
                    f"({pct:.0f}% dos ganhos).")
        if situacao is Situacao.APERTADO:
            return f"Apertado: {pct:.0f}% dos ganhos já foram gastos e restam {moeda(renda - total)}."
        return f"Folga: {pct:.0f}% dos ganhos gastos, sobram {moeda(renda - total)}."

    def total_por_forma(self) -> dict[FormaPagamento, Decimal]:
        totais = {forma: Decimal("0") for forma in FormaPagamento}
        for gasto in self._gastos:
            totais[gasto.forma_pagamento] += gasto.valor
        return totais

    def nivel_cartao(self) -> NivelCartao | None:
        """Parcelas do mês no cartão vs. ganhos: Bom (até 30%), Médio (até 50%) ou Alto."""
        if self._renda is None:
            return None
        uso = self.total_por_forma()[FormaPagamento.CREDITO] / self._renda
        if uso <= LIMIAR_CARTAO_BOM:
            return NivelCartao.BOM
        return NivelCartao.MEDIO if uso <= LIMIAR_CARTAO_MEDIO else NivelCartao.ALTO

    def verificar_situacao(self) -> None:
        """Avisa os observadores só quando a situação MUDA (evita repetir alertas)."""
        nova = self.situacao()
        if nova is not None and nova is not self._situacao:
            self._notificar(EventoOrcamento(TIPOS_SITUACAO[nova], self.mensagem_situacao()))
        self._situacao = nova

    def fixar_situacao(self) -> None:
        """Memoriza a situação atual sem avisar (usado ao abrir um mês)."""
        self._situacao = self.situacao()

    def adicionar_gasto(self, gasto: Gasto) -> None:
        if (gasto.data.month, gasto.data.year) != (self._mes, self._ano):
            raise ValueError(
                f"Gasto fora do período {self._mes:02d}/{self._ano}."
            )
        self._gastos.append(gasto)
        detalhe = ""
        if gasto.total_parcelas > 1:
            ultima = somar_meses(gasto.data, gasto.total_parcelas - gasto.parcela)
            detalhe = (f" Parcela {gasto.parcela}/{gasto.total_parcelas}, "
                       f"a última em {ultima.month:02d}/{ultima.year}.")
        self._notificar(EventoOrcamento(
            TipoEvento.GASTO_REGISTRADO,
            f"Gasto registrado: {gasto.descricao} ({moeda(gasto.valor)}) "
            f"em {gasto.categoria.value}.{detalhe}",
        ))
        self._verificar_limites(gasto.categoria)
        self.verificar_situacao()

    def remover_gasto(self, indice: int, notificar: bool = True) -> Gasto:
        if not 0 <= indice < len(self._gastos):
            raise IndexError("Índice de gasto inválido.")
        gasto = self._gastos.pop(indice)
        if notificar:
            self.verificar_situacao()
        return gasto

    def total(self) -> Decimal:
        return sum((g.valor for g in self._gastos), Decimal("0"))

    def total_por_categoria(self) -> dict[Categoria, Decimal]:
        totais = {cat: Decimal("0") for cat in Categoria}
        for gasto in self._gastos:
            totais[gasto.categoria] += gasto.valor
        return totais

    def _verificar_limites(self, categoria: Categoria) -> None:
        limite = self._limites.get(categoria)
        if limite is None:
            return
        gasto_atual = self.total_por_categoria()[categoria]
        if gasto_atual > limite:
            self._notificar(EventoOrcamento(
                TipoEvento.LIMITE_EXCEDIDO,
                f"{categoria.value}: limite de {moeda(limite)} EXCEDIDO "
                f"(gasto atual {moeda(gasto_atual)}).",
            ))
        elif gasto_atual >= limite * LIMIAR_ALERTA:
            pct = gasto_atual / limite * 100
            self._notificar(EventoOrcamento(
                TipoEvento.LIMITE_PROXIMO,
                f"{categoria.value}: {pct:.0f}% do limite de {moeda(limite)} "
                f"já utilizado.",
            ))

    # -- serialização -------------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "mes": self._mes,
            "ano": self._ano,
            "limites": {c.name: str(v) for c, v in self._limites.items()},
            "gastos": [g.to_dict() for g in self._gastos],
            "renda": None if self._renda is None else str(self._renda),
        }

    @classmethod
    def from_dict(cls, dados: dict) -> ControleMensal:
        controle = cls(dados["mes"], dados["ano"])
        controle._limites = {
            Categoria[nome]: Decimal(v) for nome, v in dados["limites"].items()
        }
        controle._gastos = [Gasto.from_dict(g) for g in dados["gastos"]]
        renda = dados.get("renda")
        controle._renda = Decimal(renda) if renda else None
        controle._situacao = controle.situacao()
        return controle


# ----------------------------------------------------------------------------
# Persistência
# ----------------------------------------------------------------------------

class RepositorioJSON:
    """Guarda um arquivo JSON por mês (ex.: gastos_2026_11.json).

    Mantém em memória o ControleMensal de cada mês já aberto, então todo o
    programa enxerga o MESMO objeto para o mesmo mês.
    """

    def __init__(self, pasta: str | Path = ".") -> None:
        self._pasta = Path(pasta)
        self._abertos: dict[tuple[int, int], ControleMensal] = {}

    def _arquivo(self, mes: int, ano: int) -> Path:
        return self._pasta / f"gastos_{ano}_{mes:02d}.json"

    def salvar(self, controle: ControleMensal) -> None:
        caminho = self._arquivo(controle.mes, controle.ano)
        caminho.write_text(
            json.dumps(controle.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def carregar(self, mes: int, ano: int) -> ControleMensal:
        chave = (mes, ano)
        if chave not in self._abertos:
            caminho = self._arquivo(mes, ano)
            if caminho.exists():
                dados = json.loads(caminho.read_text(encoding="utf-8"))
                self._abertos[chave] = ControleMensal.from_dict(dados)
            else:
                self._abertos[chave] = ControleMensal(mes, ano)
        return self._abertos[chave]


class GestorFinanceiro:
    """Coordena o que atravessa vários meses: compras parceladas e ganhos.

    Cada mês é um ControleMensal independente. O gestor descobre em quais meses
    cada parcela entra, altera esses meses e grava os arquivos.
    """

    def __init__(self, repositorio: RepositorioJSON) -> None:
        self._repo = repositorio

    def _controle_de(self, gasto: Gasto) -> ControleMensal:
        return self._repo.carregar(gasto.data.month, gasto.data.year)

    def _parcelas_da_compra(self, gasto: Gasto) -> list[Gasto]:
        """Todas as parcelas ainda existentes da compra a que o gasto pertence."""
        if gasto.total_parcelas == 1 or not gasto.compra_id:
            return [gasto]
        primeiro_dia = date(gasto.data.year, gasto.data.month, 1)
        encontradas = []
        for k in range(1, gasto.total_parcelas + 1):
            mes = somar_meses(primeiro_dia, k - gasto.parcela)
            for g in self._repo.carregar(mes.month, mes.year).gastos:
                if g.compra_id == gasto.compra_id and g.parcela == k:
                    encontradas.append(g)
                    break
        return encontradas

    def _lancar(self, gastos: list[Gasto]) -> None:
        for g in gastos:
            controle = self._controle_de(g)
            controle.adicionar_gasto(g)
            self._repo.salvar(controle)

    def _retirar(self, gastos: list[Gasto], notificar: bool) -> list[ControleMensal]:
        afetados = []
        for g in gastos:
            controle = self._controle_de(g)
            controle.remover_gasto(controle.gastos.index(g), notificar=notificar)
            self._repo.salvar(controle)
            afetados.append(controle)
        return afetados

    def registrar(self, compra: Compra) -> list[Gasto]:
        gastos = compra.gerar_gastos()  # valida tudo antes de alterar qualquer mês
        self._lancar(gastos)
        return gastos

    def compra_de(self, gasto: Gasto) -> Compra:
        """Reconstrói a compra original (valor total, data da 1ª parcela etc.)."""
        parcelas = self._parcelas_da_compra(gasto)
        primeira = min(parcelas, key=lambda g: g.parcela)
        return Compra(
            gasto.descricao,
            sum((g.valor for g in parcelas), Decimal("0")),
            gasto.categoria,
            somar_meses(primeira.data, -(primeira.parcela - 1)),
            gasto.forma_pagamento,
            gasto.total_parcelas,
        )

    def substituir(self, gasto: Gasto, nova: Compra) -> list[Gasto]:
        """Edita uma compra inteira: remove as parcelas antigas e lança as novas."""
        antigos = self._parcelas_da_compra(gasto)
        novos = nova.gerar_gastos(gasto.compra_id or None)  # valida antes de remover
        afetados = self._retirar(antigos, notificar=False)
        self._lancar(novos)
        for controle in afetados:
            controle.verificar_situacao()  # avisa só se o resultado final mudou de faixa
        return novos

    def remover(self, gasto: Gasto, apenas_esta: bool = False) -> int:
        alvos = [gasto] if apenas_esta else self._parcelas_da_compra(gasto)
        self._retirar(alvos, notificar=True)
        return len(alvos)

    def credito_nos_proximos_meses(self, mes: int, ano: int) -> Decimal:
        """Soma das parcelas de cartão já lançadas nos meses seguintes."""
        referencia = date(ano, mes, 1)
        total = Decimal("0")
        for a_frente in range(1, MAX_PARCELAS):
            futuro = somar_meses(referencia, a_frente)
            total += self._repo.carregar(futuro.month, futuro.year).total_por_forma()[
                FormaPagamento.CREDITO]
        return total

    def renda_herdada(self, mes: int, ano: int) -> Decimal | None:
        """Último ganho definido nos 12 meses anteriores (o salário se repete)."""
        referencia = date(ano, mes, 1)
        for atras in range(1, 13):
            anterior = somar_meses(referencia, -atras)
            renda = self._repo.carregar(anterior.month, anterior.year).renda
            if renda is not None:
                return renda
        return None


# ----------------------------------------------------------------------------
# Interface de linha de comando
# ----------------------------------------------------------------------------

class AppCLI:
    def __init__(self, controle: ControleMensal, repo: RepositorioJSON) -> None:
        self._controle = controle
        self._repo = repo

    # -- entradas -----------------------------------------------------------
    @staticmethod
    def _ler_valor(prompt: str) -> Decimal:
        while True:
            try:
                return Decimal(input(prompt).strip().replace(",", "."))
            except InvalidOperation:
                print("  Valor inválido. Exemplo: 49,90")

    @staticmethod
    def _escolher_categoria() -> Categoria:
        categorias = list(Categoria)
        for i, cat in enumerate(categorias, 1):
            print(f"   {i}) {cat.value}")
        while True:
            escolha = input("  Categoria: ").strip()
            if escolha.isdigit() and 1 <= int(escolha) <= len(categorias):
                return categorias[int(escolha) - 1]
            print("  Opção inválida.")

    @staticmethod
    def _ler_data(mes: int, ano: int) -> date:
        hoje = date.today()
        padrao = hoje if (hoje.month, hoje.year) == (mes, ano) else date(ano, mes, 1)
        texto = input(f"  Data (dd/mm/aaaa) [{padrao:%d/%m/%Y}]: ").strip()
        if not texto:
            return padrao
        return datetime.strptime(texto, "%d/%m/%Y").date()

    # -- ações --------------------------------------------------------------
    def _adicionar(self) -> None:
        descricao = input("  Descrição: ")
        valor = self._ler_valor("  Valor (R$): ")
        categoria = self._escolher_categoria()
        data = self._ler_data(self._controle.mes, self._controle.ano)
        self._controle.adicionar_gasto(Gasto(descricao, valor, categoria, data))
        self._repo.salvar(self._controle)

    def _listar(self) -> None:
        gastos = self._controle.gastos
        if not gastos:
            print("  Nenhum gasto registrado.")
            return
        for i, g in enumerate(sorted(gastos, key=lambda x: x.data), 1):
            print(f"  {i:>2}. {g.data:%d/%m} | {g.categoria.value:<12} | "
                  f"{g.descricao:<22} | {moeda(g.valor):>12}")

    def _resumo(self) -> None:
        totais = self._controle.total_por_categoria()
        limites = self._controle.limites
        total_geral = self._controle.total()
        print(f"\n  RESUMO {self._controle.mes:02d}/{self._controle.ano}")
        print("  " + "-" * 58)
        for cat, valor in totais.items():
            if valor == 0 and cat not in limites:
                continue
            pct = f"{valor / total_geral * 100:5.1f}%" if total_geral else "  0.0%"
            limite = limites.get(cat)
            status = ""
            if limite:
                status = (" [EXCEDIDO]" if valor > limite
                          else f" (limite {moeda(limite)})")
            print(f"  {cat.value:<12} {moeda(valor):>14} {pct}{status}")
        print("  " + "-" * 58)
        print(f"  {'TOTAL':<12} {moeda(total_geral):>14}")

    def _definir_limite(self) -> None:
        categoria = self._escolher_categoria()
        valor = self._ler_valor("  Limite mensal (R$): ")
        self._controle.definir_limite(categoria, valor)
        self._repo.salvar(self._controle)
        print(f"  Limite de {categoria.value} definido: {moeda(valor)}")

    def _remover(self) -> None:
        self._listar()
        gastos = sorted(self._controle.gastos, key=lambda x: x.data)
        if not gastos:
            return
        escolha = input("  Número do gasto a remover: ").strip()
        if not escolha.isdigit() or not 1 <= int(escolha) <= len(gastos):
            print("  Número inválido.")
            return
        alvo = gastos[int(escolha) - 1]
        indice = self._controle.gastos.index(alvo)
        self._controle.remover_gasto(indice)
        self._repo.salvar(self._controle)
        print(f"  Removido: {alvo.descricao}")

    # -- laço principal -----------------------------------------------------
    def executar(self) -> None:
        acoes = {
            "1": ("Adicionar gasto", self._adicionar),
            "2": ("Listar gastos", self._listar),
            "3": ("Resumo por categoria", self._resumo),
            "4": ("Definir limite de categoria", self._definir_limite),
            "5": ("Remover gasto", self._remover),
        }
        while True:
            print(f"\n=== CONTROLE DE GASTOS "
                  f"{self._controle.mes:02d}/{self._controle.ano} ===")
            for chave, (nome, _) in acoes.items():
                print(f" {chave}) {nome}")
            print(" 0) Sair")
            opcao = input("Escolha: ").strip()
            if opcao == "0":
                print("Até logo!")
                return
            if opcao not in acoes:
                print("  Opção inválida.")
                continue
            try:
                acoes[opcao][1]()
            except (ValueError, IndexError) as erro:
                print(f"  Erro: {erro}")


def main() -> None:
    hoje = date.today()
    repo = RepositorioJSON()
    controle = repo.carregar(hoje.month, hoje.year)

    # Inscreve os observadores (Observer em ação)
    controle.adicionar_observador(AlertaConsole())
    controle.adicionar_observador(AlertaArquivo("alertas.log"))

    AppCLI(controle, repo).executar()


if __name__ == "__main__":
    main()