"""Bogamatic SAC MCP thin client — proxies all calls to the Bogamatic API."""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from typing import Annotated, Literal, Optional
from urllib.parse import unquote

from mcp.server.fastmcp import Context, FastMCP
from pydantic import Field

from bogamatic_mcp import api

logger = logging.getLogger("bogamatic_mcp")

mcp = FastMCP("bogamatic-sac")


def _sanitize(value: str) -> str:
    return re.sub(r"[\s]+", "_", re.sub(r"[^\w\s.-]", "", value)).strip("_")


# ── Cedulas ──


@mcp.tool(
    name="get_novedades_cedulas",
    description=(
        "Get the list of electronic cedula notifications (novedades). Each cedula is marked as 'NEW' "
        "or 'SEEN'. New cedulas are those not previously fetched. All fetched cedulas are stored "
        "to avoid duplicate notifications."
    ),
)
def get_novedades_cedulas(
    pageIndex: Annotated[int, Field(description="Page index (0-based)")] = 0,
    pageSize: Annotated[int, Field(description="Number of results per page")] = 20,
    sortColumn: Annotated[str, Field(description="Column to sort by")] = "Fecha",
    sortDirection: Annotated[Literal["asc", "desc"], Field(description="Sort direction")] = "asc",
) -> dict:
    return api.post("/sac/cedulas/novedades", {
        "pageIndex": pageIndex,
        "pageSize": pageSize,
        "sortColumn": sortColumn,
        "sortDirection": sortDirection,
    })


@mcp.tool(
    name="get_detalle_cedula",
    description=(
        "Get the full detail of a specific cedula notification. Returns: matricula, destinatario, "
        "dependencia, numeroExpediente, caratula, fecha (dd/MM/yyyy), tipoOperacion, idOperacion, "
        "textoOperacion (converted to Markdown), protocolo, and adjuntos[] (each with idFichero, nombre, datosExtra)."
    ),
)
def get_detalle_cedula(
    idCedula: Annotated[str, Field(description="The cedula ID (idCedulaDestinatario from get_novedades_cedulas)")]
) -> dict:
    return api.post("/sac/cedulas/detalle", {"idCedula": idCedula})


@mcp.tool(
    name="get_resumen_cedula",
    description=(
        "Get a complete summary of a cedula in a single call. Combines get_detalle_cedula + "
        "calcular_plazo into one response. Returns: destinatario, numeroExpediente, caratula, "
        "dependencia, fecha, tipoOperacion, idOperacion, textoOperacion (Markdown), adjuntos[] "
        "(each with idFichero, nombre, datosExtra), protocolo, and plazo (with fechaInicio, "
        "fechaPlazo, diasHabilesContados, diasSaltados). "
        "Use this instead of calling get_detalle_cedula and calcular_plazo separately."
    ),
)
def get_resumen_cedula(
    idCedula: Annotated[str, Field(description="The cedula ID (field 'idCedulaDestinatario' from get_novedades_cedulas)")],
) -> dict:
    return api.post("/sac/cedulas/resumen", {"idCedula": idCedula})


# ── Expedientes ──


@mcp.tool(
    name="get_expediente",
    description=(
        "Look up a single expediente (case) by its numeroExpediente OR idExpediente. Use this at the start of any chat about a case — it returns the full expediente record plus a `partes` block grouping actores, demandados, and abogados (with `abogadosActor` / `abogadosDemandado`). The `ladoUsuario` field tells you which side of the litigation the authenticated lawyer is on (\"actor\", \"demandado\", or null if no match). The lawyer matching the user's matrícula has `esUsuario: true`. If the partes fetch fails, `partes` is null and `partesError` carries a short reason. Use the returned `idExpediente` to drive subsequent tools (get_operaciones_expediente, get_adjuntos_expediente)."
    ),
)
def get_expediente(
    numeroExpediente: Annotated[Optional[str], Field(description="Case number (e.g. '10013066')")] = None,
    idExpediente: Annotated[Optional[str], Field(description="Internal expediente ID")] = None,
) -> dict:
    return api.post("/sac/expedientes/get", {
        "numeroExpediente": numeroExpediente,
        "idExpediente": idExpediente,
    })


@mcp.tool(
    name="get_expedientes",
    description=(
        "Search legal expedientes (cases/files) belonging to the authenticated lawyer. "
        "Supports fuzzy search on 'caratula'. Partial names are valid. "
        "If the user provides an expediente number, prefer using 'numeroExpediente' "
        "as the primary filter because it uniquely identifies the expediente."
    ),
)
def get_expedientes(
    caratula: Annotated[Optional[str], Field(description="Search by case title (party name, company, etc.)")] = None,
    numeroExpediente: Annotated[Optional[str], Field(description="Search by case number")] = None,
    fechaDesde: Annotated[Optional[str], Field(description="Filter from date (YYYY-MM-DD)")] = None,
    fechaHasta: Annotated[Optional[str], Field(description="Filter to date (YYYY-MM-DD)")] = None,
    pageIndex: Annotated[int, Field(description="Page index (0-based)")] = 0,
    pageSize: Annotated[int, Field(description="Number of results per page")] = 10,
) -> list[dict]:
    return api.post("/sac/expedientes/search", {
        "caratula": caratula,
        "numeroExpediente": numeroExpediente,
        "fechaDesde": fechaDesde,
        "fechaHasta": fechaHasta,
        "pageIndex": pageIndex,
        "pageSize": pageSize,
    })


@mcp.tool(
    name="get_novedades_expedientes",
    description="Get expedientes (cases) that had activity in the last 7 days. Returns case number, title, court, status, and location.",
)
def get_novedades_expedientes(
    pageIndex: Annotated[Optional[int], Field(description="Page index (0-based), null for all")] = None,
    pageSize: Annotated[int, Field(description="Number of results per page")] = 20,
) -> list[dict]:
    return api.post("/sac/expedientes/novedades", {
        "pageIndex": pageIndex,
        "pageSize": pageSize,
    })


@mcp.tool(
    name="get_operaciones_expediente",
    description=(
        "Get all operations (movements) for a specific expediente. Each operation returns: "
        "fecha (dd/MM/yyyy), tipoOperacion, idOperacion (prefixed E:/O: — pass through as-is "
        "to other tools), adjunto (boolean), firmada, presentadoPor, ubicacion, estado, "
        "and a flattened extras dict."
    ),
)
def get_operaciones_expediente(
    idExpediente: Annotated[str, Field(description="The expediente ID (from get_novedades_expedientes or get_expedientes)")],
    includeEspeciales: Annotated[bool, Field(description="Include special operations")] = False,
) -> list[dict]:
    return api.post("/sac/expedientes/operaciones", {
        "idExpediente": idExpediente,
        "includeEspeciales": includeEspeciales,
    })


@mcp.tool(
    name="get_adjuntos_expediente",
    description=(
        "Get all attachments for an expediente. Each item returns: idFichero, idOperacion "
        "(prefixed E:/O: — pass through as-is to other tools), nombre (file name), "
        "fecha (dd/MM/yyyy), tipoOperacion, clasificacion, observaciones. "
        "Use idFichero, idOperacion and nombre as inputs for download_adjunto."
    ),
)
def get_adjuntos_expediente(
    idExpediente: Annotated[str, Field(description="Expediente ID")],
) -> list[dict]:
    return api.post("/sac/expedientes/adjuntos", {"idExpediente": idExpediente})


@mcp.tool(
    name="get_texto_operacion_expediente",
    description=(
        "Get the text content of an operation within an expediente as Markdown. "
        "Pass the idOperacion (with its E:/O: prefix) exactly as returned by "
        "get_operaciones_expediente or get_adjuntos_expediente."
    ),
)
def get_texto_operacion_expediente(
    idOperacion: Annotated[str, Field(description="Operation ID, prefixed (E:/O:) by the parent tool")],
) -> str:
    result = api.post("/sac/expedientes/texto-operacion", {"idOperacion": idOperacion})
    return result.get("texto", "")


async def _resolve_download_dir(ctx: Context) -> tuple[Path, str]:
    """Pick the destination directory for downloaded attachments.

    Cascade:
      1. First file:// root advertised by the MCP client (Cowork, Claude Code, etc.).
      2. SAC_DOWNLOAD_DIR env var, expanded.
      3. ~/Downloads/bogamatic-sac/ (cross-platform default).

    Returns (path, source_label) where source_label is one of:
    "mcp_root" | "env" | "default". The directory is created if missing.
    """
    # Level 1: MCP roots (Cowork / Claude Code project dir)
    try:
        result = await ctx.session.list_roots()
        for root in (result.roots or []):
            uri = getattr(root, "uri", None)
            if uri is None:
                continue
            # root.uri is a pydantic FileUrl — .path gives the decoded path component
            local_path = Path(unquote(uri.path))
            local_path.mkdir(parents=True, exist_ok=True)
            return local_path, "mcp_root"
    except Exception as exc:  # noqa: BLE001 — client may not implement roots; fall through
        logger.debug("MCP roots/list unavailable: %s", exc)

    # Level 2: explicit env override
    env_dir = os.getenv("SAC_DOWNLOAD_DIR", "").strip()
    if env_dir:
        path = Path(env_dir).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        return path, "env"

    # Level 3: ~/Downloads/bogamatic-sac/
    path = Path.home() / "Downloads" / "bogamatic-sac"
    path.mkdir(parents=True, exist_ok=True)
    return path, "default"


@mcp.tool(
    name="download_adjunto",
    description=(
        "Download an attachment locally. Works for both cedulas "
        "(get_detalle_cedula adjuntos[]) and expediente operations (get_adjuntos_expediente). "
        "The destination is chosen by: (1) the first file:// root from the MCP client "
        "(e.g. Cowork project dir or Claude Code project dir), (2) the SAC_DOWNLOAD_DIR "
        "env var, or (3) ~/Downloads/bogamatic-sac/. "
        "The file is named {numeroExpediente}_{fechaOperacion}_{fileName}."
    ),
)
async def download_adjunto(
    idAdjunto: Annotated[str, Field(description="Attachment ID (field 'idFichero')")],
    idOperacion: Annotated[str, Field(description="Operation ID (prefixed, as returned by parent tools)")],
    numeroExpediente: Annotated[str, Field(description="Case number, used for the local filename")],
    fechaOperacion: Annotated[str, Field(description="Operation date, used for the local filename")],
    ctx: Context,
) -> str:
    import base64

    envelope = api.post("/sac/expedientes/download-adjunto", {
        "idAdjunto": idAdjunto,
        "idOperacion": idOperacion,
    })
    content = base64.b64decode(envelope["contentBase64"])
    file_name = envelope.get("fileName", "adjunto")

    nombre_path = Path(file_name)
    extension = nombre_path.suffix.lower()
    stem = nombre_path.stem
    safe_name = f"{_sanitize(numeroExpediente)}_{_sanitize(fechaOperacion)}_{_sanitize(stem)}{extension}".lower()

    download_dir, source = await _resolve_download_dir(ctx)
    dest = download_dir / safe_name
    dest.write_bytes(content)

    logger.info("download dir: %s (source: %s)", download_dir, source)
    return f"Downloaded to {dest} ({len(content)} bytes)"


# ── Plazo ──


@mcp.tool(
    name="calcular_plazo",
    description=(
        "Given a notification date (typically from a cedula), calculates the first day a procedural "
        "deadline begins to run. Cordoba's (Argentina) procedural law grants 3 grace days after "
        "notification before any deadline starts. This tool counts 3 business days forward (skipping "
        "weekends and court holidays) and returns the date when the deadline period actually begins."
    ),
)
def calcular_plazo(
    fecha: Annotated[str, Field(description="Starting date in dd/MM/yyyy format (e.g. '28/04/2026')")]
) -> dict:
    return api.post("/sac/plazo/calcular", {"fecha": fecha})


# ── WhatsApp ──


@mcp.tool(
    name="send_whatsapp_notification",
    description=(
        "Send a WhatsApp notification about a cedula. The recipient phone number is "
        "resolved automatically from the authenticated user's account. The cedula details "
        "(destinatario, fecha, tipoOperacion, numeroExpediente, caratula) are loaded "
        "server-side from idCedula — the same ID used by get_resumen_cedula."
    ),
)
def send_whatsapp_notification(
    idCedula: Annotated[str, Field(description="Cedula ID (field 'idCedulaDestinatario' from get_novedades_cedulas)")],
) -> str:
    result = api.post("/sac/whatsapp/notify", {"idCedula": idCedula})
    return result.get("message", "Notification sent.")


def main():
    mcp.run()


if __name__ == "__main__":
    main()
