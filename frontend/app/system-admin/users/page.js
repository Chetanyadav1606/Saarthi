'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Search, Shield, Pencil, Trash2, UserCog, Loader2 } from 'lucide-react'
import AppShell from '@/components/AppShell'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'

const ROLES = ['student', 'admin', 'mentor', 'system_admin', 'department_coordinator']

export default function SysAdminUsers() {
  return <AppShell><SysAdminUsersContent /></AppShell>
}

function SysAdminUsersContent() {
  const [users, setUsers] = useState([])
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [editModal, setEditModal] = useState(false)
  const [roleModal, setRoleModal] = useState(false)
  const [deleteModal, setDeleteModal] = useState(false)
  const [selectedUser, setSelectedUser] = useState(null)
  const [editName, setEditName] = useState('')
  const [editPhone, setEditPhone] = useState('')
  const [newRole, setNewRole] = useState('')
  const [actionLoading, setActionLoading] = useState(false)

  useEffect(() => {
    loadUsers()
  }, [])

  async function loadUsers() {
    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`${API_BASE}/sysadmin/users`, { headers: { Authorization: `Bearer ${token}` } })
      if (res.ok) setUsers(await res.json())
    } catch (e) { console.error(e) } finally {
      setLoading(false)
    }
  }

  async function handleEditUser() {
    if (!selectedUser) return
    setActionLoading(true)
    try {
      const token = localStorage.getItem('token')
      const body = {}
      if (editName) body.full_name = editName
      if (editPhone) body.phone = editPhone
      const res = await fetch(`${API_BASE}/sysadmin/users/${selectedUser.id}`, {
        method: 'PATCH',
        headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      if (res.ok) {
        setEditModal(false)
        setSelectedUser(null)
        setEditName('')
        setEditPhone('')
        loadUsers()
      }
    } catch (e) { console.error(e) } finally {
      setActionLoading(false)
    }
  }

  async function handleChangeRole() {
    if (!selectedUser || !newRole) return
    setActionLoading(true)
    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`${API_BASE}/sysadmin/users/${selectedUser.id}/role?role_name=${newRole}`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.ok) {
        setRoleModal(false)
        setSelectedUser(null)
        setNewRole('')
        loadUsers()
      }
    } catch (e) { console.error(e) } finally {
      setActionLoading(false)
    }
  }

  async function handleDeleteUser() {
    if (!selectedUser) return
    setActionLoading(true)
    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`${API_BASE}/sysadmin/users/${selectedUser.id}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.ok) {
        setDeleteModal(false)
        setSelectedUser(null)
        loadUsers()
      }
    } catch (e) { console.error(e) } finally {
      setActionLoading(false)
    }
  }

  function openEdit(user) {
    setSelectedUser(user)
    setEditName(user.full_name || '')
    setEditPhone(user.phone || '')
    setEditModal(true)
  }

  function openRole(user) {
    setSelectedUser(user)
    setNewRole(user.role || 'student')
    setRoleModal(true)
  }

  function openDelete(user) {
    setSelectedUser(user)
    setDeleteModal(true)
  }

  const filtered = users.filter(u =>
    (u.full_name || '').toLowerCase().includes(search.toLowerCase()) ||
    (u.email || '').toLowerCase().includes(search.toLowerCase())
  )

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">User Management</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">View and manage all platform users</p>
      </div>

      <div className="relative max-w-sm">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
        <Input placeholder="Search users..." value={search} onChange={e => setSearch(e.target.value)} className="pl-9" />
      </div>

      {/* Edit User Modal */}
      <Dialog open={editModal} onOpenChange={setEditModal}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Edit User: {selectedUser?.full_name || selectedUser?.name}</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div>
              <label className="text-sm font-medium mb-1 block">Full Name</label>
              <Input value={editName} onChange={(e) => setEditName(e.target.value)} placeholder="Full name" />
            </div>
            <div>
              <label className="text-sm font-medium mb-1 block">Phone</label>
              <Input value={editPhone} onChange={(e) => setEditPhone(e.target.value)} placeholder="Phone number" />
            </div>
            <div>
              <label className="text-sm font-medium mb-1 block">Email</label>
              <Input value={selectedUser?.email || ''} disabled className="bg-slate-100 dark:bg-slate-800" />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setEditModal(false)}>Cancel</Button>
            <Button onClick={handleEditUser} disabled={actionLoading}>
              {actionLoading && <Loader2 className="w-4 h-4 mr-1 animate-spin" />}
              Save Changes
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Change Role Modal */}
      <Dialog open={roleModal} onOpenChange={setRoleModal}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Change Role: {selectedUser?.full_name || selectedUser?.name}</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div>
              <label className="text-sm font-medium mb-1 block">New Role</label>
              <Select value={newRole} onValueChange={setNewRole}>
                <SelectTrigger><SelectValue placeholder="Select role" /></SelectTrigger>
                <SelectContent>
                  {ROLES.map((r) => (
                    <SelectItem key={r} value={r}>{r.replace('_', ' ')}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <p className="text-xs text-slate-500">Current role: <Badge variant="secondary" className="capitalize">{selectedUser?.role?.replace('_', ' ')}</Badge></p>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setRoleModal(false)}>Cancel</Button>
            <Button onClick={handleChangeRole} disabled={actionLoading}>
              {actionLoading && <Loader2 className="w-4 h-4 mr-1 animate-spin" />}
              Change Role
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Delete Confirmation Modal */}
      <Dialog open={deleteModal} onOpenChange={setDeleteModal}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete User</DialogTitle>
          </DialogHeader>
          <div className="py-4">
            <p className="text-sm text-slate-600 dark:text-slate-400">
              Are you sure you want to delete <strong>{selectedUser?.full_name || selectedUser?.name}</strong> ({selectedUser?.email})?
              This action cannot be undone.
            </p>
            {selectedUser?.role === 'system_admin' && (
              <p className="text-sm text-rose-600 dark:text-rose-400 mt-2">Cannot delete system admin accounts.</p>
            )}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeleteModal(false)}>Cancel</Button>
            <Button variant="destructive" onClick={handleDeleteUser} disabled={actionLoading || selectedUser?.role === 'system_admin'}>
              {actionLoading && <Loader2 className="w-4 h-4 mr-1 animate-spin" />}
              Delete User
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Card>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b bg-slate-50 dark:bg-slate-800/50">
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Name</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Email</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Role</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Status</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Created</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((u) => (
                  <tr key={u.id} className="border-b border-slate-100 dark:border-slate-800">
                    <td className="py-3 px-4 text-slate-900 dark:text-white font-medium">{u.full_name || u.name}</td>
                    <td className="py-3 px-4 text-slate-600 dark:text-slate-400">{u.email}</td>
                    <td className="py-3 px-4">
                      <Badge variant={u.role === 'system_admin' ? 'destructive' : u.role === 'admin' ? 'default' : 'secondary'} className="capitalize">
                        {u.role?.replace('_', ' ') || 'student'}
                      </Badge>
                    </td>
                    <td className="py-3 px-4">
                      <Badge variant={u.is_active !== false ? 'success' : 'warning'}>{u.is_active !== false ? 'Active' : 'Inactive'}</Badge>
                    </td>
                    <td className="py-3 px-4 text-slate-500 text-xs">{u.created_at?.slice(0, 10) || '-'}</td>
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-1">
                        <Button variant="ghost" size="sm" onClick={() => openEdit(u)} title="Edit user">
                          <Pencil className="w-4 h-4" />
                        </Button>
                        <Button variant="ghost" size="sm" onClick={() => openRole(u)} title="Change role">
                          <UserCog className="w-4 h-4" />
                        </Button>
                        <Button variant="ghost" size="sm" onClick={() => openDelete(u)} title="Delete user" className="text-rose-600 hover:text-rose-700">
                          <Trash2 className="w-4 h-4" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
                {filtered.length === 0 && (
                  <tr><td colSpan={6} className="py-12 text-center text-slate-500">No users found</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
