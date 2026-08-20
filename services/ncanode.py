from typing import Any

import httpx


class NCANodeError(Exception):
    pass


class NCANodeClient:
    def __init__(self, client: httpx.AsyncClient):
        self.client = client

    async def health(self) -> bool:
        try:
            response = await self.client.get("/actuator/health")
            response.raise_for_status()
            data = response.json()
            return data.get("status") == "UP"
        except (httpx.HTTPError, ValueError, TypeError):
            return False

    async def sign_xml(
        self,
        xml: str,
        key_base64: str,
        password: str,
        key_alias: str | None = None,
    ) -> str:
        signer: dict[str, Any] = {
            "key": key_base64,
            "password": password,
        }

        if key_alias:
            signer["keyAlias"] = key_alias

        payload = {
            "xml": xml,
            "signers": [signer],
        }

        try:
            response = await self.client.post("/xml/sign", json=payload)
        except httpx.TimeoutException as exc:
            raise NCANodeError("NCANode не ответил за отведенное время") from exc
        except httpx.RequestError as exc:
            raise NCANodeError("Не удалось подключиться к NCANode") from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise NCANodeError(
                f"NCANode вернул некорректный ответ, HTTP {response.status_code}"
            ) from exc

        if response.status_code >= 400:
            message = data.get("message") if isinstance(data, dict) else None
            raise NCANodeError(
                message or f"NCANode вернул HTTP {response.status_code}"
            )

        if not isinstance(data, dict):
            raise NCANodeError("NCANode вернул ответ неизвестного формата")

        nca_status = data.get("status")
        if nca_status not in (None, 200):
            raise NCANodeError(
                str(data.get("message") or f"NCANode status={nca_status}")
            )

        signed_xml = data.get("xml")
        if not signed_xml:
            raise NCANodeError(
                str(data.get("message") or "NCANode не вернул подписанный XML")
            )

        return str(signed_xml)

    async def verify_xml(
        self,
        xml: str,
        revocation_check: list[str] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "xml": xml,
        }

        if revocation_check:
            payload["revocationCheck"] = revocation_check

        try:
            response = await self.client.post("/xml/verify", json=payload)
        except httpx.TimeoutException as exc:
            raise NCANodeError("NCANode не ответил за отведенное время") from exc
        except httpx.RequestError as exc:
            raise NCANodeError("Не удалось подключиться к NCANode") from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise NCANodeError(
                f"NCANode вернул некорректный ответ, HTTP {response.status_code}"
            ) from exc

        if response.status_code >= 400:
            message = data.get("message") if isinstance(data, dict) else None
            raise NCANodeError(
                message or f"NCANode вернул HTTP {response.status_code}"
            )

        if not isinstance(data, dict):
            raise NCANodeError("NCANode вернул ответ неизвестного формата")

        nca_status = data.get("status")
        if nca_status not in (None, 200):
            raise NCANodeError(
                str(data.get("message") or f"NCANode status={nca_status}")
            )

        return data
