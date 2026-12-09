"""Encrypted Credential Vault API (never exposes plaintext secrets after storage)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from openflow.api.deps import require_auth
from openflow.database import get_session
from openflow.models import Credential
from openflow.schemas import CredentialCreate, CredentialResponse, CredentialUpdate
from openflow.vault import get_vault

router = APIRouter(prefix="/api/credentials", tags=["credentials"], dependencies=[Depends(require_auth)])


@router.get("", response_model=list[CredentialResponse])
async def list_credentials(
    provider: str = "",
    session: AsyncSession = Depends(get_session),
) -> list[CredentialResponse]:
    stmt = select(Credential).order_by(Credential.name.asc())
    if provider.strip():
        stmt = stmt.where(Credential.provider == provider.strip())
    rows = list((await session.execute(stmt)).scalars().all())
    return [CredentialResponse.model_validate(r) for r in rows]


@router.post("", response_model=CredentialResponse, status_code=status.HTTP_201_CREATED)
async def create_credential(
    payload: CredentialCreate,
    session: AsyncSession = Depends(get_session),
) -> CredentialResponse:
    existing = await session.execute(
        select(Credential).where(Credential.name == payload.name.strip())
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Credential named '{payload.name}' already exists.",
        )

    encrypted = get_vault().encrypt_secrets(payload.secrets)
    cred = Credential(
        name=payload.name.strip(),
        provider=payload.provider.strip().lower(),
        description=payload.description.strip(),
        encrypted_payload=encrypted,
        field_keys=sorted(payload.secrets.keys()),
    )
    session.add(cred)
    await session.commit()
    await session.refresh(cred)
    return CredentialResponse.model_validate(cred)


@router.patch("/{credential_id}", response_model=CredentialResponse)
async def update_credential(
    credential_id: str,
    payload: CredentialUpdate,
    session: AsyncSession = Depends(get_session),
) -> CredentialResponse:
    cred = await session.get(Credential, credential_id)
    if cred is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Credential not found.")

    if payload.name is not None:
        cred.name = payload.name.strip()
    if payload.provider is not None:
        cred.provider = payload.provider.strip().lower()
    if payload.description is not None:
        cred.description = payload.description.strip()
    if payload.secrets is not None:
        cred.encrypted_payload = get_vault().encrypt_secrets(payload.secrets)
        cred.field_keys = sorted(payload.secrets.keys())

    await session.commit()
    await session.refresh(cred)
    return CredentialResponse.model_validate(cred)


@router.delete("/{credential_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_credential(
    credential_id: str, session: AsyncSession = Depends(get_session)
) -> None:
    cred = await session.get(Credential, credential_id)
    if cred is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Credential not found.")
    await session.delete(cred)
    await session.commit()
