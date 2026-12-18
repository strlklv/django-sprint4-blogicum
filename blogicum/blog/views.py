from django.shortcuts import get_object_or_404, render, redirect
from django.contrib.auth.forms import UserCreationForm
# Можно лучше:
# При использовании часового пояса отличного от UTC, будет
# выскакивать warning, поэтому лучше заменить время на это
# from django.utils import timezone и использовать timezone вместо datetime.
from django.utils.timezone import now

from core.constants import POSTS_BY_PAGE
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import Http404

from .forms import CommentForm, PostForm, ProfileEditForm
from .models import Category, Comment, Post


User = get_user_model()
# Надо исправить:
# Вызов now() на уровне модуля недопустим.
# POSTS = Post.objects.filter(..., pub_date__lt=now(),) Так делать нельзя.
# NOW = now()


def filtered_select_posts(posts):
    return posts.select_related(
        'author', 'category', 'location'
    ).filter(
        is_published=True,
        pub_date__lte=now(),
        category__is_published=True,
    ).annotate(
        comment_count=Count('comments')
    )


def index(request):
    post_list = filtered_select_posts(Post.objects)
    paginator = Paginator(post_list, POSTS_BY_PAGE)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'blog/index.html', {
        'page_obj': page_obj,
        'post_list': page_obj,
    })


def post_detail(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    is_public = (
        post.is_published
        and post.category is not None
        and post.category.is_published
        and post.pub_date <= now()
    )
    if not is_public and request.user != post.author:
        raise Http404

    comments = post.comments.all()
    form = CommentForm()
    context = {
        'post': post,
        'comments': comments,
        'form': form,
    }
    return render(request, 'blog/detail.html', context)


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True
    )
    post_list = filtered_select_posts(category.posts)
    paginator = Paginator(post_list, POSTS_BY_PAGE)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'blog/category.html', {
        'page_obj': page_obj,
        'category': category
    })


def register(request):
    form = UserCreationForm(request.POST or None)
    if form.is_valid():
        form.save()
        return redirect('login')
    return render(
        request,
        'registration/registration_form.html',
        {'form': form},
    )


def profile(request, username):
    profile_user = get_object_or_404(User, username=username)

    if request.user == profile_user:
        posts = (
            Post.objects.filter(author=profile_user)
            .select_related('author', 'category', 'location')
            .annotate(comment_count=Count('comments'))
        )
    else:
        posts = filtered_select_posts(
            Post.objects.filter(author=profile_user)
        )

    paginator = Paginator(posts, POSTS_BY_PAGE)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'profile': profile_user,
        'page_obj': page_obj,
    }
    return render(request, 'blog/profile.html', context)


@login_required
def edit_profile(request):
    form = ProfileEditForm(request.POST or None, instance=request.user)
    if form.is_valid():
        form.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/user.html', {'form': form})


@login_required
def post_create(request):
    form = PostForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def post_edit(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post.id)
    form = PostForm(
        request.POST or None,
        request.FILES or None,
        instance=post,
    )
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post.id)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def add_comment(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    form = CommentForm(request.POST or None)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.save()
    return redirect('blog:post_detail', post_id=post.id)


@login_required
def edit_comment(request, post_id, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id, post_id=post_id)
    if request.user != comment.author:
        return redirect('blog:post_detail', post_id=post_id)
    form = CommentForm(request.POST or None, instance=comment)
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {
        'form': form,
        'comment': comment,
    })



@login_required
def delete_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment,
        pk=comment_id,
        post_id=post_id,
    )

    if request.user != comment.author:
        return redirect(
            'blog:post_detail',
            post_id=post_id,
        )

    if request.method == 'POST':
        comment.delete()
        return redirect(
            'blog:post_detail',
            post_id=post_id,
        )

    return render(
        request,
        'blog/comment.html',
        {'comment': comment},
    )



@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post.id)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)
    form = PostForm(instance=post)
    return render(request, 'blog/create.html', {'form': form})


